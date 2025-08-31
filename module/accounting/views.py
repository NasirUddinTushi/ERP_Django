from decimal import Decimal
from django.db import transaction
from django.db.models import Sum, F
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.pagination import PageNumberPagination

from module.accounting.models import (
    AccountGroup, Account, Journal, JournalEntry, JournalLine
)
from module.accounting.serializers import (
    AccountGroupSerializer, AccountSerializer,
    JournalEntrySerializer, PaymentReceiptSerializer
)

# ---------- Shared response ----------
def api_response(success=True, message="", data=None, status_code=200, **meta):
    body = {"success": success, "message": message, "data": data, "timestamp": timezone.now().isoformat()}
    if meta: body["meta"] = meta
    return Response(body, status=status_code)

class DefaultPaginator(PageNumberPagination):
    page_size = 15
    page_size_query_param = "page_size"
    max_page_size = 200

# ---------- Helpers ----------
def _get_or_create_default_journals():
    # Ensure basic journals exist (CASH, BANK, GEN)
    Journal.objects.get_or_create(code="CASH", defaults={"name":"Cash Journal", "type":"CASH"})
    Journal.objects.get_or_create(code="BANK", defaults={"name":"Bank Journal", "type":"BANK"})
    Journal.objects.get_or_create(code="GEN",  defaults={"name":"General Journal", "type":"GENERAL"})

def _next_voucher_no(kind: str) -> str:
    """
    Very simple series: KIND-YYMM-#### e.g., PY-2508-0001
    kind ∈ {PY, RC, JV}
    """
    from django.db import connection
    prefix = {"PY":"PY","RC":"RC","JV":"JV"}[kind]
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
    return f"{prefix}-{yymm}-{last:04d}"

def _opening_offset_account():
    grp, _ = AccountGroup.objects.get_or_create(name="Opening Balance", defaults={"type":"EQUITY"})
    acc, _ = Account.objects.get_or_create(
        code="OB-000",
        defaults={"name":"Opening Balance Offset","group":grp,"is_cash_bank":False,"is_party":False}
    )
    return acc

def _post_opening_entry_if_needed(account: Account):
    if not account.opening_balance or not account.opening_date:
        return
    # Avoid duplicates: if any opening JV exists for this account on that date -> skip
    exists = JournalEntry.objects.filter(
        voucher_type="JOURNAL", lines__account=account, date=account.opening_date
    ).exists()
    if exists: return

    jv_no = _next_voucher_no("JV")
    gen, _ = Journal.objects.get_or_create(code="GEN", defaults={"name":"General Journal","type":"GENERAL"})
    entry = JournalEntry.objects.create(
        voucher_no=jv_no, date=account.opening_date, journal=gen,
        voucher_type="JOURNAL", narration=f"Opening balance for {account.code}", status="POSTED"
    )
    offset = _opening_offset_account()
    if account.opening_balance_type == "DR":
        # Dr Account, Cr Offset
        JournalLine.objects.bulk_create([
            JournalLine(entry=entry, account=account, debit=account.opening_balance),
            JournalLine(entry=entry, account=offset,  credit=account.opening_balance),
        ])
    else:
        JournalLine.objects.bulk_create([
            JournalLine(entry=entry, account=offset,  debit=account.opening_balance),
            JournalLine(entry=entry, account=account, credit=account.opening_balance),
        ])

def _ledger_balance(account_id: int, as_of=None):
    qs = JournalLine.objects.filter(account_id=account_id, entry__status="POSTED")
    if as_of:
        qs = qs.filter(entry__date__lte=as_of)
    agg = qs.aggregate(dr=Sum("debit"), cr=Sum("credit"))
    dr, cr = agg.get("dr") or Decimal("0"), agg.get("cr") or Decimal("0")
    bal = dr - cr
    nature = "DR" if bal >= 0 else "CR"
    return {"balance": abs(bal), "nature": nature}

# ---------- Account Group ----------
class GroupListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        search = request.GET.get("search","")
        qs = AccountGroup.objects.all()
        if search: qs = qs.filter(name__icontains=search)
        pg = DefaultPaginator(); page = pg.paginate_queryset(qs, request, view=self)
        ser = AccountGroupSerializer(page, many=True)
        return pg.get_paginated_response({"success":True,"message":"Ledger groups","data":ser.data})

    def post(self, request):
        ser = AccountGroupSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        obj = ser.save()
        return api_response(True,"Ledger group created",AccountGroupSerializer(obj).data,201)

class GroupDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get_object(self, pk): return AccountGroup.objects.filter(pk=pk).first()

    def get(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False,"Group not found",status_code=404)
        return api_response(True,"Group detail",AccountGroupSerializer(obj).data)

    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False,"Group not found",404)
        ser = AccountGroupSerializer(obj, data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        ser.save(); return api_response(True,"Group updated",ser.data)

    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False,"Group not found",404)
        obj.delete(); return api_response(True,"Group deleted")

# ---------- Ledger (Account) ----------
class LedgerListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """List ledgers with filters: group, is_cash_bank, is_party, search"""
        qs = Account.objects.select_related("group").all()
        if gid := request.GET.get("group"): qs = qs.filter(group_id=gid)
        if "is_cash_bank" in request.GET:
            qs = qs.filter(is_cash_bank=request.GET.get("is_cash_bank") in ["1","true","True"])
        if "is_party" in request.GET:
            qs = qs.filter(is_party=request.GET.get("is_party") in ["1","true","True"])
        if s := request.GET.get("search"):
            qs = qs.filter(models.Q(name__icontains=s) | models.Q(code__icontains=s) | models.Q(mobile__icontains=s))
        pg = DefaultPaginator(); page = pg.paginate_queryset(qs, request, view=self)
        ser = AccountSerializer(page, many=True)
        return pg.get_paginated_response({"success":True,"message":"Ledgers","data":ser.data})

    @transaction.atomic
    def post(self, request):
        """
        Create ledger. If opening balance is provided, auto-post a JV.
        """
        ser = AccountSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        obj = ser.save()
        _get_or_create_default_journals()
        _post_opening_entry_if_needed(obj)
        return api_response(True,"Ledger created",AccountSerializer(obj).data,201)

class LedgerDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get_object(self, pk): return Account.objects.filter(pk=pk).first()

    def get(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False,"Ledger not found",404)
        return api_response(True,"Ledger detail",AccountSerializer(obj).data)

    @transaction.atomic
    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False,"Ledger not found",404)
        ser = AccountSerializer(obj, data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        obj = ser.save()
        # Opening figure changed? try posting opening JV (idempotent)
        _post_opening_entry_if_needed(obj)
        return api_response(True,"Ledger updated",AccountSerializer(obj).data)

    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False,"Ledger not found",404)
        # safety: prevent delete if any posted line exists
        has_lines = JournalLine.objects.filter(account=obj).exists()
        if has_lines:
            return api_response(False,"Cannot delete: ledger used in vouchers.",400)
        obj.delete(); return api_response(True,"Ledger deleted")

class LedgerBalanceAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, pk):
        as_of = request.GET.get("as_of")
        bal = _ledger_balance(pk, as_of)
        return api_response(True,"Ledger balance",bal)

# ---------- Payment / Receipt ----------
class PaymentVoucherAPI(APIView):
    """
    Create-and-post Payment voucher in one call (matches your UI).
    Business rule: Dr Party, Cr Cash/Bank
    """
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        _get_or_create_default_journals()
        ser = PaymentReceiptSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        data = ser.validated_data
        # resolve accounts
        try:
            cash = Account.objects.get(id=data["payment_mode_account"], is_cash_bank=True)
            party = Account.objects.get(id=data["party_account"])
        except Account.DoesNotExist:
            return api_response(False,"Invalid ledger(s) supplied.",400)

        if data["amount"] <= 0:
            return api_response(False,"Amount must be > 0",400)

        # create entry
        voucher_no = _next_voucher_no("PY")
        entry = JournalEntry.objects.create(
            voucher_no=voucher_no, date=data["date"], journal_id=data["journal"],
            voucher_type="PAYMENT", narration=data.get("note",""), status="DRAFT"
        )
        JournalLine.objects.bulk_create([
            JournalLine(entry=entry, account=party, debit=data["amount"]),
            JournalLine(entry=entry, account=cash,  credit=data["amount"]),
        ])
        # balance check
        agg = entry.lines.aggregate(dr=Sum("debit"), cr=Sum("credit"))
        if (agg["dr"] or 0) != (agg["cr"] or 0):
            return api_response(False,"Voucher not balanced.",400)
        entry.status = "POSTED"; entry.save(update_fields=["status"])
        return api_response(True,"Payment posted",JournalEntrySerializer(entry).data,201)

class ReceiptVoucherAPI(APIView):
    """
    Create-and-post Receipt voucher. Rule: Dr Cash/Bank, Cr Party
    """
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        _get_or_create_default_journals()
        ser = PaymentReceiptSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False,"Validation error",ser.errors,400)
        data = ser.validated_data
        try:
            cash = Account.objects.get(id=data["payment_mode_account"], is_cash_bank=True)
            party = Account.objects.get(id=data["party_account"])
        except Account.DoesNotExist:
            return api_response(False,"Invalid ledger(s) supplied.",400)
        if data["amount"] <= 0:
            return api_response(False,"Amount must be > 0",400)

        voucher_no = _next_voucher_no("RC")
        entry = JournalEntry.objects.create(
            voucher_no=voucher_no, date=data["date"], journal_id=data["journal"],
            voucher_type="RECEIPT", narration=data.get("note",""), status="DRAFT"
        )
        JournalLine.objects.bulk_create([
            JournalLine(entry=entry, account=cash,  debit=data["amount"]),
            JournalLine(entry=entry, account=party, credit=data["amount"]),
        ])
        agg = entry.lines.aggregate(dr=Sum("debit"), cr=Sum("credit"))
        if (agg["dr"] or 0) != (agg["cr"] or 0):
            return api_response(False,"Voucher not balanced.",400)
        entry.status = "POSTED"; entry.save(update_fields=["status"])
        return api_response(True,"Receipt posted",JournalEntrySerializer(entry).data,201)

# ---------- Cash Register (Cashbook) ----------
class CashBookAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        GET /api/accounting/cashbook/?account=<cash_or_bank_account_id>&date_from=YYYY-MM-DD&date_to=YYYY-MM-DD
        """
        acc_id = request.GET.get("account")
        if not acc_id:
            return api_response(False,"Query param 'account' (cash/bank ledger id) is required.",400)
        df = request.GET.get("date_from")
        dt = request.GET.get("date_to")

        qs = JournalLine.objects.select_related("entry").filter(account_id=acc_id, entry__status="POSTED")
        if df: qs = qs.filter(entry__date__gte=df)
        if dt: qs = qs.filter(entry__date__lte=dt)
        rows = [{
            "date": ln.entry.date,
            "voucher_no": ln.entry.voucher_no,
            "type": ln.entry.voucher_type,
            "narration": ln.entry.narration,
            "debit": ln.debit, "credit": ln.credit
        } for ln in qs.order_by("entry__date","entry_id","id")]

        bal = _ledger_balance(acc_id, as_of=dt)
        return api_response(True,"Cashbook", {"rows":rows, "closing_balance":bal})
