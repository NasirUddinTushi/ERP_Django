from decimal import Decimal
from django.db import transaction, connection, models
from django.utils import timezone
from django.db.models import Sum
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework import status

from module.purchase.models import PurchaseVoucher, PurchaseLine, PurchaseReturnVoucher, PurchaseReturnLine
from module.purchase.serializers import (
    PurchaseCreateSerializer, PurchaseDetailSerializer,
    PurchaseReturnCreateSerializer, PurchaseReturnDetailSerializer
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
    # Journals
    Journal.objects.get_or_create(code="PUR", defaults={"name":"Purchase Journal","type":"PURCHASE"})
    Journal.objects.get_or_create(code="CASH", defaults={"name":"Cash Journal","type":"CASH"})
    Journal.objects.get_or_create(code="BANK", defaults={"name":"Bank Journal","type":"BANK"})
    Journal.objects.get_or_create(code="GEN", defaults={"name":"General Journal","type":"GENERAL"})
    # Purchases Expense ledger (for Dr)
    grp, _ = AccountGroup.objects.get_or_create(name="Purchases", defaults={"type":"EXPENSE"})
    Account.objects.get_or_create(code="PUR-EXP", defaults={"name":"Purchases Expense","group":grp})

def _next_series(prefix: str) -> str:
    """
    Series table (shared) -> prefix-YYMM-##### (e.g., P-2508-00019, PR-2508-00003)
    """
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

def _ap_payment(party: Account, cash_bank: Account, amount: Decimal, date, note=""):
    """
    Dr Party, Cr Cash/Bank  (uses Payment voucher in accounting)
    """
    j = Journal.objects.get(code="CASH") if cash_bank else Journal.objects.get(code="GEN")
    entry = JournalEntry.objects.create(
        voucher_no=_next_series("PY"), date=date, journal=j,
        voucher_type="PAYMENT", narration=note or "Purchase payment", status="DRAFT"
    )
    JournalLine.objects.bulk_create([
        JournalLine(entry=entry, account=party, debit=amount),
        JournalLine(entry=entry, account=cash_bank, credit=amount),
    ])
    entry.status = "POSTED"; entry.save(update_fields=["status"])
    return entry

def _post_purchase_bill(supplier: Account, amount: Decimal, date, narration=""):
    """
    Dr Purchases Expense, Cr Supplier (AP)
    """
    exp = Account.objects.get(code="PUR-EXP")
    j = Journal.objects.get(code="PUR")
    entry = JournalEntry.objects.create(
        voucher_no=_next_series("JV"), date=date, journal=j,
        voucher_type="JOURNAL", narration=narration or "Purchase bill", status="DRAFT"
    )
    JournalLine.objects.bulk_create([
        JournalLine(entry=entry, account=exp,     debit=amount),
        JournalLine(entry=entry, account=supplier, credit=amount),
    ])
    entry.status = "POSTED"; entry.save(update_fields=["status"])
    return entry

# ========== PURCHASE ==========
class PurchaseListCreateAPI(APIView):
    """
    GET  : List + filters (supplier, date range, search by number)
    POST : Create + POST purchase voucher (lines nested) and accounting entries.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = PurchaseVoucher.objects.select_related("supplier").all()
        if sid := request.GET.get("supplier"): qs = qs.filter(supplier_id=sid)
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        if s := request.GET.get("search"):     qs = qs.filter(number__icontains=s)

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [ # slim list for "Purchase Voucher List"
            {"id":v.id,"number":v.number,"date":v.date,"total_amount":v.total_amount,
             "paid_amount":v.paid_amount,"due_amount":v.due_amount,"supplier":v.supplier.name}
            for v in page
        ]
        return pg.get_paginated_response({"success":True,"message":"Purchase vouchers","data":data})

    @transaction.atomic
    def post(self, request):
        _ensure_min_setup()
        ser = PurchaseCreateSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        data = ser.validated_data

        # supplier resolve + optional cash/bank validation
        try:
            supplier = Account.objects.get(id=data["supplier"], is_party=True)
        except Account.DoesNotExist:
            return api_response(False,"Invalid supplier",400)

        paid_amount = Decimal(data.get("paid_amount", "0") or "0")
        cash_acct = None
        if "payment_mode_account" in data:
            try:
                cash_acct = Account.objects.get(id=data["payment_mode_account"], is_cash_bank=True)
            except Account.DoesNotExist:
                return api_response(False,"Invalid payment_mode_account",400)

        # create voucher
        number = _next_series("P")
        v = PurchaseVoucher.objects.create(
            number=number, date=data["date"], supplier=supplier, notes=data.get("notes","")
        )

        # lines
        total = Decimal("0")
        line_objs = []
        for ln in data["lines"]:
            prod = Product.objects.get(id=ln["product"])
            qty  = Decimal(str(ln["qty"]))
            rate = Decimal(str(ln["unit_rate"]))
            if qty <= 0 or rate < 0:
                return api_response(False,"qty > 0 & unit_rate >= 0 হতে হবে",400)
            amount = qty * rate
            total += amount
            line_objs.append(PurchaseLine(voucher=v, product=prod, qty=qty, unit_rate=rate, amount=amount))
        PurchaseLine.objects.bulk_create(line_objs)

        # totals
        if paid_amount < 0 or paid_amount > total:
            return api_response(False,"paid_amount 0..total এর মধ্যে হতে হবে",400)
        v.total_amount = total
        v.paid_amount  = paid_amount
        v.due_amount   = total - paid_amount
        v.status = "POSTED"
        v.save(update_fields=["total_amount","paid_amount","due_amount","status"])

        # accounting: bill + optional payment
        _post_purchase_bill(supplier, total, v.date, narration=f"Bill for {v.number}")
        if paid_amount and cash_acct:
            _ap_payment(supplier, cash_acct, paid_amount, v.date, note=f"Payment for {v.number}")

        return api_response(True,"Purchase posted", PurchaseDetailSerializer(v).data, 201)

class PurchaseDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, pk):
        v = PurchaseVoucher.objects.select_related("supplier").prefetch_related("lines").filter(pk=pk).first()
        if not v: return api_response(False,"Purchase not found",404)
        return api_response(True,"Purchase detail", PurchaseDetailSerializer(v).data)

# summary cards: total voucher, total amount, total cash, total due
class PurchaseSummaryAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = PurchaseVoucher.objects.filter(status="POSTED")
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        agg = qs.aggregate(
            vouchers=Sum(models.Value(1, output_field=models.IntegerField())),
            total_amount=Sum("total_amount"),
            total_cash=Sum("paid_amount"),
            total_due=Sum("due_amount"),
        )
        data = {
            "total_voucher": agg["vouchers"] or 0,
            "total_amount":  str(agg["total_amount"] or 0),
            "total_cash_amount": str(agg["total_cash"] or 0),
            "total_due_amount":  str(agg["total_due"] or 0),
        }
        return api_response(True,"Purchase summary", data)

# ========== PURCHASE RETURN ==========
class PurchaseReturnListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = PurchaseReturnVoucher.objects.select_related("supplier").all()
        if sid := request.GET.get("supplier"): qs = qs.filter(supplier_id=sid)
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        if s := request.GET.get("search"):     qs = qs.filter(number__icontains=s)

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [{"id":v.id,"number":v.number,"date":v.date,"total_amount":v.total_amount,"supplier":v.supplier.name} for v in page]
        return pg.get_paginated_response({"success":True,"message":"Purchase returns","data":data})

    @transaction.atomic
    def post(self, request):
        _ensure_min_setup()
        ser = PurchaseReturnCreateSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        data = ser.validated_data

        try:
            supplier = Account.objects.get(id=data["supplier"], is_party=True)
        except Account.DoesNotExist:
            return api_response(False,"Invalid supplier",400)

        number = _next_series("PR")
        rv = PurchaseReturnVoucher.objects.create(number=number, date=data["date"], supplier=supplier, notes=data.get("notes",""))

        total = Decimal("0")
        items = []
        for ln in data["lines"]:
            prod = Product.objects.get(id=ln["product"])
            qty  = Decimal(str(ln["qty"])); rate = Decimal(str(ln["unit_rate"]))
            if qty <= 0 or rate < 0:
                return api_response(False,"qty > 0 & unit_rate >= 0 হতে হবে",400)
            amount = qty * rate
            total += amount
            items.append(PurchaseReturnLine(voucher=rv, product=prod, qty=qty, unit_rate=rate, amount=amount))
        PurchaseReturnLine.objects.bulk_create(items)

        rv.total_amount = total; rv.status = "POSTED"; rv.save(update_fields=["total_amount","status"])

        # accounting: Purchase Return -> Dr AP, Cr Purchases Expense
        exp = Account.objects.get(code="PUR-EXP")
        j   = Journal.objects.get(code="PUR")
        entry = JournalEntry.objects.create(
            voucher_no=_next_series("JV"), date=rv.date, journal=j,
            voucher_type="JOURNAL", narration=f"Purchase return {rv.number}", status="DRAFT"
        )
        JournalLine.objects.bulk_create([
            JournalLine(entry=entry, account=supplier, debit=total),  # reduce AP
            JournalLine(entry=entry, account=exp,      credit=total),
        ])
        entry.status = "POSTED"; entry.save(update_fields=["status"])

        return api_response(True,"Purchase return posted", PurchaseReturnDetailSerializer(rv).data, 201)

class PurchaseReturnDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, pk):
        rv = PurchaseReturnVoucher.objects.select_related("supplier").prefetch_related("lines").filter(pk=pk).first()
        if not rv: return api_response(False,"Return not found",404)
        return api_response(True,"Purchase return detail", PurchaseReturnDetailSerializer(rv).data)

class PurchaseReturnSummaryAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = PurchaseReturnVoucher.objects.filter(status="POSTED")
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        agg = qs.aggregate(
            vouchers=Sum(models.Value(1, output_field=models.IntegerField())),
            total_amount=Sum("total_amount"),
        )
        data = {"total_voucher": agg["vouchers"] or 0, "total_amount": str(agg["total_amount"] or 0)}
        return api_response(True,"Purchase return summary", data)
