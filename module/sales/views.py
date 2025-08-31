from decimal import Decimal
from django.db import transaction, connection, models
from django.utils import timezone
from django.db.models import Sum, Q
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework import status

from module.sales.models import SaleVoucher, SaleLine, SaleReturnVoucher, SaleReturnLine
from module.sales.serializers import (
    SaleCreateSerializer, SaleDetailSerializer,
    SaleReturnCreateSerializer, SaleReturnDetailSerializer
)
from module.products.models import Product
from module.accounting.models import Account, AccountGroup, Journal, JournalEntry, JournalLine

# ---------- unified response ----------
def api_response(success=True, message="", data=None, status_code=200, **meta):
    body = {"success":success,"message":message,"data":data,"timestamp":timezone.now().isoformat()}
    if meta: body["meta"] = meta
    return Response(body, status=status_code)

class DefaultPaginator(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 200

# ---------- helpers ----------
def _ensure_min_setup():
    # Journals & Ledgers for sales
    Journal.objects.get_or_create(code="SAL", defaults={"name":"Sales Journal","type":"SALES"})
    Journal.objects.get_or_create(code="CASH", defaults={"name":"Cash Journal","type":"CASH"})
    Journal.objects.get_or_create(code="BANK", defaults={"name":"Bank Journal","type":"BANK"})
    Journal.objects.get_or_create(code="GEN",  defaults={"name":"General Journal","type":"GENERAL"})

    grp_rev, _ = AccountGroup.objects.get_or_create(name="Sales Revenue", defaults={"type":"INCOME"})
    Account.objects.get_or_create(code="SAL-REV", defaults={"name":"Sales Revenue","group":grp_rev})
    grp_ret, _ = AccountGroup.objects.get_or_create(name="Sales Return", defaults={"type":"EXPENSE"})
    Account.objects.get_or_create(code="SAL-RET", defaults={"name":"Sales Return","group":grp_ret})

def _next_series(prefix: str) -> str:
    yymm = timezone.now().strftime("%y%m")
    key = f"{prefix}-{yymm}"
    with connection.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS accounting_series (series_key varchar(16) primary key, last_num integer)")
        cur.execute("SELECT last_num FROM accounting_series WHERE series_key=%s", [key])
        row = cur.fetchone()
        if row:
            last = row[0] + 1
            cur.execute("UPDATE accounting_series SET last_num=%s WHERE series_key=%s", [last, key])
        else:
            last = 1
            cur.execute("INSERT INTO accounting_series(series_key,last_num) VALUES(%s,%s)", [key, last])
    return f"{prefix}-{yymm}-{last:05d}"

def _receipt(customer: Account, cash_bank: Account, amount: Decimal, date, note=""):
    j = Journal.objects.get(code="CASH") if cash_bank else Journal.objects.get(code="GEN")
    entry = JournalEntry.objects.create(
        voucher_no=_next_series("RC"), date=date, journal=j,
        voucher_type="RECEIPT", narration=note or "Sales receipt", status="DRAFT"
    )
    JournalLine.objects.bulk_create([
        JournalLine(entry=entry, account=cash_bank, debit=amount),
        JournalLine(entry=entry, account=customer, credit=amount),
    ])
    entry.status = "POSTED"; entry.save(update_fields=["status"])
    return entry

def _post_sales_invoice(customer: Account, amount: Decimal, date, narration=""):
    rev = Account.objects.get(code="SAL-REV")
    j   = Journal.objects.get(code="SAL")
    entry = JournalEntry.objects.create(
        voucher_no=_next_series("JV"), date=date, journal=j,
        voucher_type="JOURNAL", narration=narration or "Sales invoice", status="DRAFT"
    )
    JournalLine.objects.bulk_create([
        JournalLine(entry=entry, account=customer, debit=amount),  # A/R
        JournalLine(entry=entry, account=rev,      credit=amount), # Revenue (net)
    ])
    entry.status = "POSTED"; entry.save(update_fields=["status"])
    return entry

# ========== SALES ==========
class SaleListCreateAPI(APIView):
    """
    GET  : Sales list + filters (customer, date range, brand via lines, search by number)
    POST : Create sale voucher (+ accounting post, optional cash receipt)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = SaleVoucher.objects.select_related("customer").all()

        if cid := request.GET.get("customer"): qs = qs.filter(customer_id=cid)
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        if s := request.GET.get("search"):     qs = qs.filter(number__icontains=s)

        # Optional brand filter (through lines)
        if bid := request.GET.get("brand"):
            qs = qs.filter(lines__product__brand_id=bid).distinct()

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [
            {"id":v.id,"number":v.number,"date":v.date,"customer":v.customer.name,
             "total_amount":v.total_amount,"discount_amount":v.discount_amount,
             "cash_amount":v.cash_amount,"due_amount":v.due_amount}
            for v in page
        ]
        return pg.get_paginated_response({"success":True,"message":"Sales vouchers","data":data})

    @transaction.atomic
    def post(self, request):
        _ensure_min_setup()
        from module.sales.serializers import SaleCreateSerializer, SaleDetailSerializer
        ser = SaleCreateSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        data = ser.validated_data

        try:
            customer = Account.objects.get(id=data["customer"], is_party=True)
        except Account.DoesNotExist:
            return api_response(False,"Invalid customer",400)

        cash_acct = None
        cash_amount = Decimal(data.get("cash_amount","0") or "0")
        if "payment_mode_account" in data:
            try:
                cash_acct = Account.objects.get(id=data["payment_mode_account"], is_cash_bank=True)
            except Account.DoesNotExist:
                return api_response(False,"Invalid payment_mode_account",400)

        number = _next_series("SL")
        v = SaleVoucher.objects.create(number=number, date=data["date"], customer=customer, notes=data.get("notes",""))

        total = Decimal("0")
        items = []
        for ln in data["lines"]:
            prod = Product.objects.get(id=ln["product"])
            qty  = Decimal(str(ln["qty"])); rate = Decimal(str(ln["unit_rate"]))
            if qty <= 0 or rate < 0:
                return api_response(False,"qty > 0 & unit_rate >= 0 হতে হবে",400)
            amt = qty * rate
            total += amt
            items.append(SaleLine(voucher=v, product=prod, qty=qty, unit_rate=rate, amount=amt))
        SaleLine.objects.bulk_create(items)

        discount = Decimal(data.get("discount_amount","0") or "0")
        if discount < 0 or discount > total:
            return api_response(False,"discount_amount 0..total এর মধ্যে হতে হবে",400)

        net = total - discount
        if cash_amount < 0 or cash_amount > net:
            return api_response(False,"cash_amount 0..net এর মধ্যে হতে হবে",400)

        v.total_amount    = total
        v.discount_amount = discount
        v.cash_amount     = cash_amount
        v.due_amount      = net - cash_amount
        v.status = "POSTED"
        v.save(update_fields=["total_amount","discount_amount","cash_amount","due_amount","status"])

        # Accounting: invoice posting (net)
        _post_sales_invoice(customer, net, v.date, narration=f"Invoice {v.number}")
        # Optional cash receipt
        if cash_amount and cash_acct:
            _receipt(customer, cash_acct, cash_amount, v.date, note=f"Cash for {v.number}")

        return api_response(True,"Sale posted", SaleDetailSerializer(v).data, 201)

class SaleDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, pk):
        v = SaleVoucher.objects.select_related("customer").prefetch_related("lines").filter(pk=pk).first()
        if not v: return api_response(False,"Sale not found",404)
        from module.sales.serializers import SaleDetailSerializer
        return api_response(True,"Sale detail", SaleDetailSerializer(v).data)

class SaleSummaryAPI(APIView):
    """Dashboard cards: total voucher/amount/cash/due"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = SaleVoucher.objects.filter(status="POSTED")
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        agg = qs.aggregate(
            vouchers=Sum(models.Value(1, output_field=models.IntegerField())),
            total_amount=Sum("total_amount"),
            total_cash=Sum("cash_amount"),
            total_due=Sum("due_amount"),
        )
        data = {
            "total_voucher": agg["vouchers"] or 0,
            "total_amount":  str(agg["total_amount"] or 0),
            "total_cash_amount": str(agg["total_cash"] or 0),
            "total_due_amount":  str(agg["total_due"] or 0),
        }
        return api_response(True,"Sales summary", data)

# ========== SALES RETURN ==========
class SaleReturnListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = SaleReturnVoucher.objects.select_related("customer").all()
        if cid := request.GET.get("customer"): qs = qs.filter(customer_id=cid)
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        if s := request.GET.get("search"):     qs = qs.filter(number__icontains=s)

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [{"id":v.id,"number":v.number,"date":v.date,"total_amount":v.total_amount,"customer":v.customer.name} for v in page]
        return pg.get_paginated_response({"success":True,"message":"Sales returns","data":data})

    @transaction.atomic
    def post(self, request):
        _ensure_min_setup()
        ser = SaleReturnCreateSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        data = ser.validated_data
        try:
            customer = Account.objects.get(id=data["customer"], is_party=True)
        except Account.DoesNotExist:
            return api_response(False,"Invalid customer",400)

        number = _next_series("SR")
        rv = SaleReturnVoucher.objects.create(number=number, date=data["date"], customer=customer, notes=data.get("notes",""))

        total = Decimal("0")
        items = []
        for ln in data["lines"]:
            prod = Product.objects.get(id=ln["product"])
            qty  = Decimal(str(ln["qty"])); rate = Decimal(str(ln["unit_rate"]))
            if qty <= 0 or rate < 0:
                return api_response(False,"qty > 0 & unit_rate >= 0 হতে হবে",400)
            amt = qty * rate
            total += amt
            items.append(SaleReturnLine(voucher=rv, product=prod, qty=qty, unit_rate=rate, amount=amt))
        SaleReturnLine.objects.bulk_create(items)

        rv.total_amount = total; rv.status="POSTED"; rv.save(update_fields=["total_amount","status"])

        # Accounting: Sales Return (credit note)
        ret = Account.objects.get(code="SAL-RET")
        j   = Journal.objects.get(code="SAL")
        entry = JournalEntry.objects.create(
            voucher_no=_next_series("JV"), date=rv.date, journal=j,
            voucher_type="JOURNAL", narration=f"Sales return {rv.number}", status="DRAFT"
        )
        JournalLine.objects.bulk_create([
            JournalLine(entry=entry, account=ret,     debit=total),
            JournalLine(entry=entry, account=customer, credit=total),
        ])
        entry.status = "POSTED"; entry.save(update_fields=["status"])

        return api_response(True,"Sales return posted", SaleReturnDetailSerializer(rv).data, 201)

class SaleReturnDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, pk):
        rv = SaleReturnVoucher.objects.select_related("customer").prefetch_related("lines").filter(pk=pk).first()
        if not rv: return api_response(False,"Return not found",404)
        from module.sales.serializers import SaleReturnDetailSerializer
        return api_response(True,"Sales return detail", SaleReturnDetailSerializer(rv).data)

class SaleReturnSummaryAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = SaleReturnVoucher.objects.filter(status="POSTED")
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        agg = qs.aggregate(
            vouchers=Sum(models.Value(1, output_field=models.IntegerField())),
            total_amount=Sum("total_amount"),
        )
        data = {"total_voucher": agg["vouchers"] or 0, "total_amount": str(agg["total_amount"] or 0)}
        return api_response(True,"Sales return summary", data)
