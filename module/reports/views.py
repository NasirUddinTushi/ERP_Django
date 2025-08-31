from decimal import Decimal
from django.db.models import Sum, F, Q, Value
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

# cross-app models
from module.accounting.models import Account, AccountGroup, JournalEntry, JournalLine
from module.purchase.models import PurchaseVoucher, PurchaseLine, PurchaseReturnVoucher, PurchaseReturnLine
from module.sales.models import SaleVoucher, SaleLine, SaleReturnVoucher, SaleReturnLine
from module.products.models import Product

# ---------- helpers ----------
def api_response(success=True, message="", data=None, status_code=200, **meta):
    body = {"success": success, "message": message, "data": data, "timestamp": timezone.now().isoformat()}
    if meta: body["meta"] = meta
    return Response(body, status=status_code)

class DefaultPaginator(PageNumberPagination):
    page_size = 30
    page_size_query_param = "page_size"
    max_page_size = 500

def _parse_dates(request):
    return request.GET.get("date_from"), request.GET.get("date_to")

def _opening_balance(ledger_id, date_from=None):
    qs = JournalLine.objects.filter(account_id=ledger_id, entry__status="POSTED")
    if date_from:
        qs = qs.filter(entry__date__lt=date_from)
    agg = qs.aggregate(dr=Coalesce(Sum("debit"), 0), cr=Coalesce(Sum("credit"), 0))
    bal = Decimal(agg["dr"]) - Decimal(agg["cr"])
    return {"amount": str(abs(bal)), "type": "DR" if bal >= 0 else "CR"}

def _balance_as_of(ledger_id, as_of=None):
    qs = JournalLine.objects.filter(account_id=ledger_id, entry__status="POSTED")
    if as_of:
        qs = qs.filter(entry__date__lte=as_of)
    agg = qs.aggregate(dr=Coalesce(Sum("debit"), 0), cr=Coalesce(Sum("credit"), 0))
    bal = Decimal(agg["dr"]) - Decimal(agg["cr"])
    return {"amount": str(abs(bal)), "type": "DR" if bal >= 0 else "CR"}

# ==================== LEDGER ====================
class LedgerDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        ledger_id = request.GET.get("ledger")
        if not ledger_id: return api_response(False, "ledger required", 400)
        df, dt = _parse_dates(request)
        opening = _opening_balance(ledger_id, df)

        qs = JournalLine.objects.select_related("entry","account").filter(account_id=ledger_id, entry__status="POSTED")
        if df: qs = qs.filter(entry__date__gte=df)
        if dt: qs = qs.filter(entry__date__lte=dt)
        qs = qs.order_by("entry__date", "entry_id", "id")

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs, request, view=self)
        rows = []
        running = Decimal(opening["amount"]) * (1 if opening["type"]=="DR" else -1)
        for ln in page:
            running += Decimal(ln.debit) - Decimal(ln.credit)
            rows.append({
                "date": ln.entry.date,
                "voucher_no": ln.entry.voucher_no,
                "type": ln.entry.voucher_type,
                "narration": ln.entry.narration,
                "debit": str(ln.debit),
                "credit": str(ln.credit),
                "running_balance": str(abs(running)),
                "running_nature": "DR" if running >= 0 else "CR",
            })
        return pg.get_paginated_response({"success": True, "message": "Ledger detail", "data": {"opening": opening, "rows": rows}})

class LedgerOpeningAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        ledger = request.GET.get("ledger"); date = request.GET.get("date")
        if not ledger or not date: return api_response(False, "ledger & date required", 400)
        return api_response(True, "Ledger opening", _opening_balance(ledger, date))

class LedgerCurrentAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        ledger = request.GET.get("ledger")
        date = request.GET.get("date")
        if not ledger: return api_response(False, "ledger required", 400)
        return api_response(True, "Ledger current balance", _balance_as_of(ledger, date))

class LedgerDatewiseBalanceAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        ledger = request.GET.get("ledger")
        if not ledger: return api_response(False, "ledger required", 400)
        df, dt = _parse_dates(request)
        opening = _opening_balance(ledger, df)

        qs = JournalLine.objects.filter(account_id=ledger, entry__status="POSTED")
        if df: qs = qs.filter(entry__date__gte=df)
        if dt: qs = qs.filter(entry__date__lte=dt)
        daily = (qs.values("entry__date")
                   .annotate(debit=Coalesce(Sum("debit"), 0), credit=Coalesce(Sum("credit"), 0))
                   .order_by("entry__date"))

        rows, running = [], Decimal(opening["amount"]) * (1 if opening["type"]=="DR" else -1)
        for d in daily:
            running += Decimal(d["debit"]) - Decimal(d["credit"])
            rows.append({
                "date": d["entry__date"],
                "debit": str(d["debit"]),
                "credit": str(d["credit"]),
                "running_balance": str(abs(running)),
                "running_nature": "DR" if running >= 0 else "CR",
            })
        return api_response(True, "Date-wise ledger balance", {"opening": opening, "rows": rows})

class LedgerGroupBalanceAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        group_id = request.GET.get("group")
        as_of = request.GET.get("date")
        if not group_id: return api_response(False, "group required", 400)
        accounts = Account.objects.filter(group_id=group_id)
        total = Decimal("0")
        for acc in accounts:
            bal = _balance_as_of(acc.id, as_of)
            amt = Decimal(bal["amount"]) * (1 if bal["type"]=="DR" else -1)
            total += amt
        out = {"amount": str(abs(total)), "type": "DR" if total >= 0 else "CR"}
        return api_response(True, "Ledger group balance", out)

# ==================== PAYMENT / RECEIPT ====================
def _payment_queryset():
    return JournalEntry.objects.filter(voucher_type="PAYMENT", status="POSTED")
def _receipt_queryset():
    return JournalEntry.objects.filter(voucher_type="RECEIPT", status="POSTED")

class PaymentVoucherAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        number = request.GET.get("number")
        if not number: return api_response(False, "number required", 400)
        e = _payment_queryset().filter(voucher_no=number).first()
        if not e: return api_response(False, "Voucher not found", 404)
        lines = JournalLine.objects.filter(entry=e).select_related("account")
        out = {"voucher_no": e.voucher_no, "date": e.date, "narration": e.narration,
               "lines": [{"account": ln.account_id, "account_name": ln.account.name,
                          "debit": str(ln.debit), "credit": str(ln.credit)} for ln in lines]}
        return api_response(True, "Payment voucher", out)

class PaymentListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = _payment_queryset()
        df, dt = _parse_dates(request)
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        if s := request.GET.get("search"): qs = qs.filter(Q(voucher_no__icontains=s) | Q(narration__icontains=s))
        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [{"voucher_no":e.voucher_no, "date":e.date, "narration":e.narration} for e in page]
        return pg.get_paginated_response({"success":True, "message":"Payment list", "data":data})

class PaymentLedgerListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        ledger = request.GET.get("ledger"); df, dt = _parse_dates(request)
        if not ledger: return api_response(False, "ledger required", 400)
        qs = _payment_queryset().filter(lines__account_id=ledger, lines__debit__gt=0).distinct()
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        data = [{"voucher_no":e.voucher_no, "date":e.date,
                 "amount": str(JournalLine.objects.filter(entry=e, account_id=ledger).aggregate(s=Coalesce(Sum("debit"),0))["s"])} for e in qs.order_by("-date","-id")]
        return api_response(True, "Ledger-wise payment list", data)

class PaymentModeListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        mode_acc = request.GET.get("mode_account"); df, dt = _parse_dates(request)
        if not mode_acc: return api_response(False, "mode_account required", 400)
        qs = _payment_queryset().filter(lines__account_id=mode_acc, lines__credit__gt=0).distinct()
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        data = [{"voucher_no":e.voucher_no, "date":e.date,
                 "amount": str(JournalLine.objects.filter(entry=e, account_id=mode_acc).aggregate(s=Coalesce(Sum("credit"),0))["s"])} for e in qs.order_by("-date","-id")]
        return api_response(True, "Payment-mode wise list", data)

# Receipt (same pattern)
class ReceiptVoucherAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        number = request.GET.get("number")
        if not number: return api_response(False, "number required", 400)
        e = _receipt_queryset().filter(voucher_no=number).first()
        if not e: return api_response(False, "Voucher not found", 404)
        lines = JournalLine.objects.filter(entry=e).select_related("account")
        out = {"voucher_no": e.voucher_no, "date": e.date, "narration": e.narration,
               "lines": [{"account": ln.account_id, "account_name": ln.account.name,
                          "debit": str(ln.debit), "credit": str(ln.credit)} for ln in lines]}
        return api_response(True, "Receipt voucher", out)

class ReceiptListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = _receipt_queryset()
        df, dt = _parse_dates(request)
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        if s := request.GET.get("search"): qs = qs.filter(Q(voucher_no__icontains=s) | Q(narration__icontains=s))
        data = [{"voucher_no":e.voucher_no, "date":e.date, "narration":e.narration} for e in qs.order_by("-date","-id")]
        return api_response(True, "Receipt list", data)

class ReceiptLedgerListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        ledger = request.GET.get("ledger"); df, dt = _parse_dates(request)
        if not ledger: return api_response(False, "ledger required", 400)
        qs = _receipt_queryset().filter(lines__account_id=ledger, lines__credit__gt=0).distinct()
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        data = [{"voucher_no":e.voucher_no, "date":e.date,
                 "amount": str(JournalLine.objects.filter(entry=e, account_id=ledger).aggregate(s=Coalesce(Sum("credit"),0))["s"])} for e in qs.order_by("-date","-id")]
        return api_response(True, "Ledger-wise receipt list", data)

class ReceiptModeListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        mode_acc = request.GET.get("mode_account"); df, dt = _parse_dates(request)
        if not mode_acc: return api_response(False, "mode_account required", 400)
        qs = _receipt_queryset().filter(lines__account_id=mode_acc, lines__debit__gt=0).distinct()
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        data = [{"voucher_no":e.voucher_no, "date":e.date,
                 "amount": str(JournalLine.objects.filter(entry=e, account_id=mode_acc).aggregate(s=Coalesce(Sum("debit"),0))["s"])} for e in qs.order_by("-date","-id")]
        return api_response(True, "Receipt-mode wise list", data)

# ==================== PURCHASE ====================
class PurchaseVoucherAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        number = request.GET.get("number")
        if not number: return api_response(False, "number required", 400)
        v = PurchaseVoucher.objects.filter(number=number).first()
        if not v: return api_response(False, "Voucher not found", 404)
        lines = PurchaseLine.objects.filter(voucher=v).select_related("product")
        data = {
            "number": v.number, "date": v.date, "supplier": v.supplier.name,
            "total_amount": str(v.total_amount), "paid_amount": str(v.paid_amount), "due_amount": str(v.due_amount),
            "lines": [{"product": l.product_id, "product_name": l.product.name, "qty": str(l.qty),
                       "unit_rate": str(l.unit_rate), "amount": str(l.amount)} for l in lines]
        }
        return api_response(True, "Purchase voucher", data)

class PurchaseListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = PurchaseVoucher.objects.all()
        df, dt = _parse_dates(request)
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        if sid := request.GET.get("supplier"): qs = qs.filter(supplier_id=sid)
        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [{"number":v.number,"date":v.date,"supplier":v.supplier.name,
                 "total_amount":str(v.total_amount),"paid_amount":str(v.paid_amount),"due_amount":str(v.due_amount)} for v in page]
        return pg.get_paginated_response({"success":True,"message":"Purchase list","data":data})

class PurchaseLedgerListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        ledger = request.GET.get("ledger"); df, dt = _parse_dates(request)
        if not ledger: return api_response(False, "ledger required", 400)
        qs = PurchaseVoucher.objects.filter(supplier_id=ledger)
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        data = [{"number":v.number,"date":v.date,"total_amount":str(v.total_amount),
                 "paid_amount":str(v.paid_amount),"due_amount":str(v.due_amount)} for v in qs.order_by("-date","-id")]
        return api_response(True, "Supplier-wise purchases", data)

class PurchaseProductReportAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        df, dt = _parse_dates(request)
        qs = PurchaseLine.objects.select_related("voucher","product")
        if df: qs = qs.filter(voucher__date__gte=df)
        if dt: qs = qs.filter(voucher__date__lte=dt)
        if pid := request.GET.get("product"): qs = qs.filter(product_id=pid)
        rows = (qs.values("product_id","product__name")
                  .annotate(qty=Coalesce(Sum("qty"),0), amount=Coalesce(Sum("amount"),0))
                  .order_by("product__name"))
        data = [{"product":r["product_id"],"product_name":r["product__name"],"qty":str(r["qty"]),"amount":str(r["amount"])} for r in rows]
        return api_response(True, "Product purchase summary", data)

class PurchaseReturnListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = PurchaseReturnVoucher.objects.all()
        df, dt = _parse_dates(request)
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        if sid := request.GET.get("supplier"): qs = qs.filter(supplier_id=sid)
        data = [{"number":v.number,"date":v.date,"supplier":v.supplier.name,"total_amount":str(v.total_amount)} for v in qs.order_by("-date","-id")]
        return api_response(True, "Purchase return list", data)

# ==================== SALES ====================
class SalesVoucherAPI(APIView):
    """Sale Voucher (by Vh No)"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        number = request.GET.get("number")
        if not number: return api_response(False, "number required", 400)
        v = SaleVoucher.objects.filter(number=number).first()
        if not v: return api_response(False, "Voucher not found", 404)
        lines = SaleLine.objects.filter(voucher=v).select_related("product")
        data = {
            "number": v.number, "date": v.date, "customer": v.customer.name,
            "total_amount": str(v.total_amount), "discount": str(v.discount_amount),
            "cash_amount": str(v.cash_amount), "due_amount": str(v.due_amount),
            "lines": [{"product": l.product_id, "product_name": l.product.name, "qty": str(l.qty),
                       "unit_rate": str(l.unit_rate), "amount": str(l.amount)} for l in lines]
        }
        return api_response(True, "Sale voucher", data)

class SalesListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = SaleVoucher.objects.all()
        df, dt = _parse_dates(request)
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        if cid := request.GET.get("customer"): qs = qs.filter(customer_id=cid)
        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [{"number":v.number,"date":v.date,"customer":v.customer.name,"total_amount":str(v.total_amount),
                 "discount":str(v.discount_amount),"cash_amount":str(v.cash_amount),"due_amount":str(v.due_amount)} for v in page]
        return pg.get_paginated_response({"success":True,"message":"Sales list","data":data})

class SalesLedgerDetailAPI(APIView):
    """Date-wise Ledger Sale Voucher Detail with optional Group/Brand/Product filters (flat line rows)"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        cid = request.GET.get("customer")
        if not cid: return api_response(False, "customer required", 400)
        df, dt = _parse_dates(request)
        qs = SaleLine.objects.select_related("voucher","product","product__brand","product__group").filter(voucher__customer_id=cid)
        if df: qs = qs.filter(voucher__date__gte=df)
        if dt: qs = qs.filter(voucher__date__lte=dt)
        if gid := request.GET.get("group"):  qs = qs.filter(product__group_id=gid)
        if bid := request.GET.get("brand"):  qs = qs.filter(product__brand_id=bid)
        if pid := request.GET.get("product"): qs = qs.filter(product_id=pid)

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("voucher__date","voucher_id"), request, view=self)
        rows = [{"voucher_no":l.voucher.number,"date":l.voucher.date,
                 "product":l.product_id,"product_name":l.product.name,
                 "group": l.product.group.name if l.product.group_id else None,
                 "brand": l.product.brand.name if l.product.brand_id else None,
                 "qty":str(l.qty),"unit_rate":str(l.unit_rate),"amount":str(l.amount)} for l in page]
        return pg.get_paginated_response({"success":True,"message":"Ledger sale detail","data":rows})

class SalesReturnVoucherAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        number = request.GET.get("number")
        if not number: return api_response(False, "number required", 400)
        v = SaleReturnVoucher.objects.filter(number=number).first()
        if not v: return api_response(False, "Voucher not found", 404)
        lines = SaleReturnLine.objects.filter(voucher=v).select_related("product")
        data = {"number": v.number, "date": v.date, "customer": v.customer.name, "total_amount": str(v.total_amount),
                "lines": [{"product": l.product_id, "product_name": l.product.name, "qty": str(l.qty),
                           "unit_rate": str(l.unit_rate), "amount": str(l.amount)} for l in lines]}
        return api_response(True, "Sale return voucher", data)

class SalesReturnListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = SaleReturnVoucher.objects.all()
        df, dt = _parse_dates(request)
        if df: qs = qs.filter(date__gte=df)
        if dt: qs = qs.filter(date__lte=dt)
        if cid := request.GET.get("customer"): qs = qs.filter(customer_id=cid)
        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [{"number":v.number,"date":v.date,"customer":v.customer.name,"total_amount":str(v.total_amount)} for v in page]
        return pg.get_paginated_response({"success":True,"message":"Sales return list","data":data})

class SalesReturnLedgerDetailAPI(APIView):
    """Date-wise Ledger Sale Return Detail with Group/Brand/Product filters"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        cid = request.GET.get("customer")
        if not cid: return api_response(False, "customer required", 400)
        df, dt = _parse_dates(request)
        qs = SaleReturnLine.objects.select_related("voucher","product","product__brand","product__group").filter(voucher__customer_id=cid)
        if df: qs = qs.filter(voucher__date__gte=df)
        if dt: qs = qs.filter(voucher__date__lte=dt)
        if gid := request.GET.get("group"):  qs = qs.filter(product__group_id=gid)
        if bid := request.GET.get("brand"):  qs = qs.filter(product__brand_id=bid)
        if pid := request.GET.get("product"): qs = qs.filter(product_id=pid)

        rows = [{"voucher_no":l.voucher.number,"date":l.voucher.date,"product":l.product_id,"product_name":l.product.name,
                 "group": l.product.group.name if l.product.group_id else None,
                 "brand": l.product.brand.name if l.product.brand_id else None,
                 "qty":str(l.qty),"unit_rate":str(l.unit_rate),"amount":str(l.amount)} for l in qs.order_by("voucher__date","voucher_id")]
        return api_response(True,"Ledger sale return detail",rows)

# ==================== SALES ANALYSIS ====================
class SalesAnalysisAPI(APIView):
    """
    type:
      - monthly            : মাসওয়ারি বিশ্লেষণ
      - top_products       : সর্বাধিক বিক্রিত পণ্য (limit)
      - top_customers      : শীর্ষ গ্রাহক (limit)
      - brand              : ব্র্যান্ডভিত্তিক
      - ledger_group       : Ledger Group summary (customer->group)
      - ledger_calendar    : গ্রাহকভিত্তিক মাসিক টাইম সিরিজ
    Optional filters: customer, brand, product, group
    """
    permission_classes = [IsAuthenticated]
    def get(self, request):
        typ = request.GET.get("type","monthly")
        df, dt = _parse_dates(request)

        base = SaleLine.objects.select_related("voucher","product","product__brand","voucher__customer__group")
        if df: base = base.filter(voucher__date__gte=df)
        if dt: base = base.filter(voucher__date__lte=dt)
        if cid := request.GET.get("customer"): base = base.filter(voucher__customer_id=cid)
        if gid := request.GET.get("group"):    base = base.filter(voucher__customer__group_id=gid)
        if bid := request.GET.get("brand"):    base = base.filter(product__brand_id=bid)
        if pid := request.GET.get("product"):  base = base.filter(product_id=pid)

        if typ == "top_products":
            limit = int(request.GET.get("limit", 20))
            rows = (base.values("product_id","product__name")
                        .annotate(qty=Coalesce(Sum("qty"),0), amount=Coalesce(Sum("amount"),0))
                        .order_by("-amount")[:limit])
            data = [{"product":r["product_id"],"product_name":r["product__name"],"qty":str(r["qty"]),"amount":str(r["amount"])} for r in rows]
            return api_response(True,"Top products",data)

        if typ == "top_customers":
            limit = int(request.GET.get("limit", 20))
            rows = (base.values("voucher__customer_id","voucher__customer__name")
                        .annotate(qty=Coalesce(Sum("qty"),0), amount=Coalesce(Sum("amount"),0))
                        .order_by("-amount")[:limit])
            data = [{"customer":r["voucher__customer_id"],"customer_name":r["voucher__customer__name"],
                     "qty":str(r["qty"]),"amount":str(r["amount"])} for r in rows]
            return api_response(True,"Top customers",data)

        if typ == "brand":
            rows = (base.values("product__brand_id","product__brand__name")
                        .annotate(qty=Coalesce(Sum("qty"),0), amount=Coalesce(Sum("amount"),0))
                        .order_by("product__brand__name"))
            data = [{"brand":r["product__brand_id"],"brand_name":r["product__brand__name"],
                     "qty":str(r["qty"]),"amount":str(r["amount"])} for r in rows]
            return api_response(True,"Brand-wise sales",data)

        if typ == "ledger_group":
            rows = (base.values("voucher__customer__group_id","voucher__customer__group__name")
                        .annotate(qty=Coalesce(Sum("qty"),0), amount=Coalesce(Sum("amount"),0))
                        .order_by("voucher__customer__group__name"))
            data = [{"ledger_group":r["voucher__customer__group_id"],"ledger_group_name":r["voucher__customer__group__name"],
                     "qty":str(r["qty"]),"amount":str(r["amount"])} for r in rows]
            return api_response(True,"Ledger-group sales",data)

        if typ == "ledger_calendar":
            rows = (base.annotate(month=TruncMonth("voucher__date"))
                        .values("voucher__customer_id","voucher__customer__name","month")
                        .annotate(amount=Coalesce(Sum("amount"),0))
                        .order_by("voucher__customer__name","month"))
            data = [{"customer":r["voucher__customer_id"],"customer_name":r["voucher__customer__name"],
                     "month": r["month"], "amount": str(r["amount"])} for r in rows]
            return api_response(True,"Ledger calendar series",data)

        # default: monthly
        rows = (base.annotate(month=TruncMonth("voucher__date"))
                    .values("month")
                    .annotate(qty=Coalesce(Sum("qty"),0), amount=Coalesce(Sum("amount"),0))
                    .order_by("month"))
        data = [{"month":r["month"],"qty":str(r["qty"]),"amount":str(r["amount"])} for r in rows]
        return api_response(True,"Monthly sales",data)

# ==================== PRODUCT INFO / STOCK ====================
class ProductInfoAPI(APIView):
    """Product Information (group/brand/product filter)"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = Product.objects.select_related("group","brand","unit").all()
        if gid := request.GET.get("group"): qs = qs.filter(group_id=gid)
        if bid := request.GET.get("brand"): qs = qs.filter(brand_id=bid)
        if s := request.GET.get("search"): qs = qs.filter(Q(name__icontains=s) | Q(barcode__icontains=s))
        data = [{"id":p.id,"name":p.name,
                 "group": p.group.name if p.group_id else None,
                 "brand": p.brand.name if p.brand_id else None,
                 "unit": p.unit.name if getattr(p,"unit_id",None) else None,
                 "purchase_rate": str(p.purchase_rate), "sale_rate": str(p.sale_rate),
                 "barcode": p.barcode, "warranty_day": getattr(p,"warranty_day",0)} for p in qs.order_by("name")]
        return api_response(True,"Product information",data)

class ProductPriceListAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = Product.objects.select_related("group","brand","unit").all()
        if gid := request.GET.get("group"): qs = qs.filter(group_id=gid)
        if bid := request.GET.get("brand"): qs = qs.filter(brand_id=bid)
        data = [{"product":p.id,"product_name":p.name,
                 "unit": p.unit.name if getattr(p,"unit_id",None) else None,
                 "purchase_rate": str(p.purchase_rate), "sale_rate": str(p.sale_rate)} for p in qs.order_by("name")]
        return api_response(True,"Product price list",data)

def _stock_components(df=None, dt=None, as_of=None):
    """helper: return dicts of qty by product for IN/OUT/RET flows"""
    def _range(qs, date_field):
        if as_of:
            return qs.filter(**{f"{date_field}__lte": as_of})
        if df: qs = qs.filter(**{f"{date_field}__gte": df})
        if dt: qs = qs.filter(**{f"{date_field}__lte": dt})
        return qs

    pin  = _range(PurchaseLine.objects.select_related("voucher"), "voucher__date")
    sout = _range(SaleLine.objects.select_related("voucher"), "voucher__date")
    prt  = _range(PurchaseReturnLine.objects.select_related("voucher"), "voucher__date")
    srt  = _range(SaleReturnLine.objects.select_related("voucher"), "voucher__date")

    agg = lambda q: {a["product_id"]: Decimal(a["qty"]) for a in q.values("product_id").annotate(qty=Coalesce(Sum("qty"),0))}
    return agg(pin), agg(sout), agg(prt), agg(srt)

class ProductStockCurrentAPI(APIView):
    """Product Current Stock (qty)"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        gid = request.GET.get("group"); bid = request.GET.get("brand")
        prods = Product.objects.all()
        if gid: prods = prods.filter(group_id=gid)
        if bid: prods = prods.filter(brand_id=bid)

        pin,sout,prt,srt = _stock_components(as_of=request.GET.get("as_of"))
        rows=[]
        for p in prods.order_by("name"):
            qty = pin.get(p.id,0) - prt.get(p.id,0) - sout.get(p.id,0) + srt.get(p.id,0)
            rows.append({"product":p.id,"product_name":p.name,"stock_qty":str(qty)})
        return api_response(True,"Product current stock",rows)

class ProductStockCurrentValueAPI(APIView):
    """Product Current Stock Balance (qty & value using purchase_rate)"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        gid = request.GET.get("group"); bid = request.GET.get("brand")
        prods = Product.objects.all()
        if gid: prods = prods.filter(group_id=gid)
        if bid: prods = prods.filter(brand_id=bid)

        pin,sout,prt,srt = _stock_components(as_of=request.GET.get("as_of"))
        rows=[]
        for p in prods.order_by("name"):
            qty = pin.get(p.id,0) - prt.get(p.id,0) - sout.get(p.id,0) + srt.get(p.id,0)
            value = Decimal(p.purchase_rate) * Decimal(qty)
            rows.append({"product":p.id,"product_name":p.name,"stock_qty":str(qty),"stock_value":str(value)})
        return api_response(True,"Product current stock balance",rows)

class ProductStockAPI(APIView):
    """
    Date-wise Product Stock (range বা as_of— দুটোই সাপোর্ট)
    - date_from & date_to দিলে period stock movement
    - as_of দিলে ঐ তারিখ পর্যন্ত cumulative stock
    Optional filter: product/group/brand
    """
    permission_classes = [IsAuthenticated]
    def get(self, request):
        df, dt = _parse_dates(request)
        as_of = request.GET.get("as_of")
        gid = request.GET.get("group"); bid = request.GET.get("brand"); pid = request.GET.get("product")

        prods = Product.objects.all()
        if gid: prods = prods.filter(group_id=gid)
        if bid: prods = prods.filter(brand_id=bid)
        if pid: prods = prods.filter(id=pid)

        pin,sout,prt,srt = _stock_components(df, dt, as_of)
        rows=[]
        for p in prods.order_by("name"):
            qty = pin.get(p.id,0) - prt.get(p.id,0) - sout.get(p.id,0) + srt.get(p.id,0)
            rows.append({"product":p.id,"product_name":p.name,"stock_qty":str(qty)})
        return api_response(True,"Product stock",rows)

# ==================== PROFIT & LOSS ====================
class ProfitLossAPI(APIView):
    """Generic P&L from accounting groups: INCOME vs EXPENSE"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        df, dt = _parse_dates(request)
        qs = JournalLine.objects.select_related("account","entry").filter(entry__status="POSTED")
        if df: qs = qs.filter(entry__date__gte=df)
        if dt: qs = qs.filter(entry__date__lte=dt)

        inc = qs.filter(account__group__type="INCOME").values("account__group__name").annotate(amount=Coalesce(Sum(F("credit")-F("debit")),0))
        exp = qs.filter(account__group__type="EXPENSE").values("account__group__name").annotate(amount=Coalesce(Sum(F("debit")-F("credit")),0))
        income = [{"group":r["account__group__name"],"amount":str(r["amount"])} for r in inc]
        expense = [{"group":r["account__group__name"],"amount":str(r["amount"])} for r in exp]
        total_income = str(sum(Decimal(i["amount"]) for i in income))
        total_expense= str(sum(Decimal(e["amount"]) for e in expense))
        net = str(Decimal(total_income)-Decimal(total_expense))
        return api_response(True,"Profit & Loss",{"income":income,"expense":expense,"total_income":total_income,"total_expense":total_expense,"net_profit":net})

# simplified costing: product.purchase_rate as cost
def _gross_cost_qs(df, dt):
    qs = SaleLine.objects.select_related("voucher","product")
    if df: qs = qs.filter(voucher__date__gte=df)
    if dt: qs = qs.filter(voucher__date__lte=dt)
    return qs

class ProfitLossVoucherAPI(APIView):
    """Voucher-wise Gross Profit"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        df, dt = _parse_dates(request)
        qs = _gross_cost_qs(df, dt)
        rows = (qs.values("voucher_id","voucher__number","voucher__date")
                  .annotate(sales=Coalesce(Sum("amount"),0),
                            cost=Coalesce(Sum(F("qty")*F("product__purchase_rate")),0))
                  .order_by("voucher__date","voucher__number"))
        data = [{"voucher":r["voucher__number"],"date":r["voucher__date"],
                 "sales":str(r["sales"]), "cost":str(r["cost"]),
                 "gross_profit": str(Decimal(r["sales"])-Decimal(r["cost"]))} for r in rows]
        return api_response(True,"Voucher-wise P&L",data)

class ProfitLossLedgerVoucherAPI(APIView):
    """Ledger (customer)-wise Voucher Profit & Loss"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        cid = request.GET.get("customer")
        if not cid: return api_response(False,"customer required",400)
        df, dt = _parse_dates(request)
        qs = _gross_cost_qs(df, dt).filter(voucher__customer_id=cid)
        rows = (qs.values("voucher_id","voucher__number","voucher__date")
                  .annotate(sales=Coalesce(Sum("amount"),0),
                            cost=Coalesce(Sum(F("qty")*F("product__purchase_rate")),0))
                  .order_by("voucher__date","voucher__number"))
        data = [{"voucher":r["voucher__number"],"date":r["voucher__date"],
                 "sales":str(r["sales"]), "cost":str(r["cost"]),
                 "gross_profit": str(Decimal(r["sales"])-Decimal(r["cost"]))} for r in rows]
        return api_response(True,"Ledger voucher-wise P&L",data)

class ProfitLossProductGroupAPI(APIView):
    """Product Group-wise Profit & Loss"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        df, dt = _parse_dates(request)
        qs = _gross_cost_qs(df, dt).select_related("product__group")
        rows = (qs.values("product__group_id","product__group__name")
                  .annotate(sales=Coalesce(Sum("amount"),0),
                            cost=Coalesce(Sum(F("qty")*F("product__purchase_rate")),0))
                  .order_by("product__group__name"))
        data = [{"group":r["product__group_id"],"group_name":r["product__group__name"],
                 "sales":str(r["sales"]), "cost":str(r["cost"]),
                 "gross_profit": str(Decimal(r["sales"])-Decimal(r["cost"]))} for r in rows]
        return api_response(True,"Product-group P&L",data)

class ProfitLossProductAPI(APIView):
    """Product-wise Profit & Loss"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        df, dt = _parse_dates(request)
        pid = request.GET.get("product")
        qs = _gross_cost_qs(df, dt)
        if pid: qs = qs.filter(product_id=pid)
        rows = (qs.values("product_id","product__name")
                  .annotate(sales=Coalesce(Sum("amount"),0),
                            cost=Coalesce(Sum(F("qty")*F("product__purchase_rate")),0))
                  .order_by("product__name"))
        data = [{"product":r["product_id"],"product_name":r["product__name"],
                 "sales":str(r["sales"]), "cost":str(r["cost"]),
                 "gross_profit": str(Decimal(r["sales"])-Decimal(r["cost"]))} for r in rows]
        return api_response(True,"Product-wise P&L",data)
