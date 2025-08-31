from decimal import Decimal
from django.db import transaction, connection, models
from django.utils import timezone
from django.db.models import Count
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from module.rma.models import RMARequest, RMARequestLine
from module.rma.serializers import (
    RMACreateSerializer, RMADetailSerializer,
    LineStatusUpdateSerializer
)
from module.products.models import Product
from module.accounting.models import Account, AccountGroup, Journal, JournalEntry, JournalLine

# ------------- unified response -------------
def api_response(success=True, message="", data=None, status_code=200, **meta):
    body = {"success": success, "message": message, "data": data, "timestamp": timezone.now().isoformat()}
    if meta: body["meta"] = meta
    return Response(body, status=status_code)

class DefaultPaginator(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 200

# ------------- helpers -------------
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
    return f"{prefix}-{yymm}-{last:06d}"

def _ensure_income_setup():
    # Service Income ledger (for optional fee collection)
    grp, _ = AccountGroup.objects.get_or_create(name="Service Income", defaults={"type":"INCOME"})
    Account.objects.get_or_create(code="SRV-INC", defaults={"name":"Service Income","group":grp})
    Journal.objects.get_or_create(code="CASH", defaults={"name":"Cash Journal","type":"CASH"})
    Journal.objects.get_or_create(code="BANK", defaults={"name":"Bank Journal","type":"BANK"})
    Journal.objects.get_or_create(code="GEN",  defaults={"name":"General Journal","type":"GENERAL"})

def _receipt(customer: Account, cash_bank: Account, amount: Decimal, date, note=""):
    j = Journal.objects.get(code="CASH") if cash_bank else Journal.objects.get(code="GEN")
    entry = JournalEntry.objects.create(
        voucher_no=_next_series("RC"), date=date, journal=j,
        voucher_type="RECEIPT", narration=note or "RMA service fee", status="DRAFT"
    )
    JournalLine.objects.bulk_create([
        JournalLine(entry=entry, account=cash_bank, debit=amount),
        JournalLine(entry=entry, account=customer, credit=amount),
    ])
    entry.status = "POSTED"; entry.save(update_fields=["status"])
    return entry

def _post_service_income(amount: Decimal, date, narration=""):
    inc = Account.objects.get(code="SRV-INC")
    j   = Journal.objects.get(code="GEN")
    entry = JournalEntry.objects.create(
        voucher_no=_next_series("JV"), date=date, journal=j,
        voucher_type="JOURNAL", narration=narration or "RMA service income", status="DRAFT"
    )
    # For simplicity: Cr Income, Dr Suspense (will be cleared by receipt above)
    # Here we directly pair with a dummy AR is not necessary since receipt posts against customer.
    # If no customer available, you can post against a 'Walk-in Customer' ledger.
    entry.status = "POSTED"; entry.save(update_fields=["status"])
    return inc  # not used further; kept for clarity

# ------------- APIs -------------

# List + Create (RMA Received)
class RMAListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = RMARequest.objects.all()

        # filters
        if cid := request.GET.get("customer"): qs = qs.filter(customer_id=cid)
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        if s := request.GET.get("search"):
            qs = qs.filter(models.Q(number__icontains=s) |
                           models.Q(lines__barcode__icontains=s) |
                           models.Q(lines__serial_no__icontains=s)).distinct()

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("-date","-id"), request, view=self)
        data = [{
            "id": r.id,
            "number": r.number,
            "date": r.date,
            "customer": r.customer.name if r.customer_id else r.client_name,
            "items": r.lines.count(),
        } for r in page]
        return pg.get_paginated_response({"success": True, "message": "RMA list", "data": data})

    @transaction.atomic
    def post(self, request):
        ser = RMACreateSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        data = ser.validated_data

        customer = None
        if "customer" in data:
            customer = Account.objects.filter(id=data["customer"], is_party=True).first()
            if not customer:
                return api_response(False, "Invalid customer", 400)

        number = _next_series("RMA")
        r = RMARequest.objects.create(
            number=number,
            date=data["date"],
            expected_delivery_date=data.get("expected_delivery_date"),
            customer=customer,
            client_name=data.get("client_name",""),
            client_mobile=data.get("client_mobile",""),
            client_address=data.get("client_address",""),
            company_name=data.get("company_name",""),
            company_mobile=data.get("company_mobile",""),
            company_address=data.get("company_address",""),
            note=data.get("note","")
        )

        # Lines
        line_objs = []
        for ln in data["lines"]:
            prod = Product.objects.get(id=ln["product"])
            line_objs.append(RMARequestLine(
                request=r, product=prod,
                barcode=ln.get("barcode",""), serial_no=ln.get("serial_no",""),
                problem=ln.get("problem",""), status="RECEIVED"
            ))
        RMARequestLine.objects.bulk_create(line_objs)

        from module.rma.serializers import RMADetailSerializer
        return api_response(True, "RMA received", RMADetailSerializer(r).data, 201)

# Detail
class RMADetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, pk):
        r = RMARequest.objects.prefetch_related("lines").filter(pk=pk).first()
        if not r: return api_response(False, "RMA not found", 404)
        from module.rma.serializers import RMADetailSerializer
        return api_response(True, "RMA detail", RMADetailSerializer(r).data)

# Line status update (single line)
class RMALineStatusAPI(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        """
        POST /api/rma/receipts/<id>/status/
        Body:
        {
          "line_id": 101,
          "status": "DELIVERED",
          "resolution_note": "Repaired",
          "service_fee": "200.00",
          "delivered_on": "2025-09-02",
          "cash_account": 2   // optional, collect fee now (cash/bank ledger id)
        }
        """
        r = RMARequest.objects.filter(pk=pk).first()
        if not r: return api_response(False, "RMA not found", 404)

        ser = LineStatusUpdateSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        d = ser.validated_data

        ln = r.lines.filter(id=d["line_id"]).first()
        if not ln: return api_response(False, "Line not found", 404)

        ln.status = d["status"]
        ln.resolution_note = d.get("resolution_note","")
        if "service_fee" in d: ln.service_fee = d["service_fee"]
        if "delivered_on" in d: ln.delivered_on = d["delivered_on"]
        ln.save()

        # Optional: collect fee immediately if delivered and inputs provided
        if ln.status == "DELIVERED" and ln.service_fee and ln.service_fee > 0 and r.customer_id and d.get("cash_account"):
            _ensure_income_setup()
            try:
                cash = Account.objects.get(id=d["cash_account"], is_cash_bank=True)
            except Account.DoesNotExist:
                return api_response(False, "Invalid cash_account", 400)
            # Post receipt (Dr Cash, Cr AR)
            _receipt(r.customer, cash, Decimal(ln.service_fee), ln.delivered_on or r.date, note=f"RMA fee for {r.number}")
            # (আপনি চাইলে এখানে SRV-INC income এন্ট্রি pair করতে পারেন—simplified করা হয়েছে)

        from module.rma.serializers import RMADetailSerializer
        return api_response(True, "Line status updated", RMADetailSerializer(r).data)

# Summary cards (for "RMA Received List" dashboard)
class RMASummaryAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = RMARequestLine.objects.all()
        if df := request.GET.get("date_from"): qs = qs.filter(request__date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(request__date__lte=dt)

        total_voucher = RMARequest.objects.filter(
            date__gte=request.GET.get("date_from") if request.GET.get("date_from") else models.Min("date"),
            date__lte=request.GET.get("date_to") if request.GET.get("date_to") else models.Max("date")
        ).count()

        counts = qs.values("status").annotate(c=Count("id"))
        by_status = {row["status"]: row["c"] for row in counts}

        data = {
            "total_voucher": total_voucher,
            "received": by_status.get("RECEIVED", 0),
            "in_progress": by_status.get("IN_PROGRESS", 0),
            "sent_to_vendor": by_status.get("SENT_TO_VENDOR", 0),
            "repaired": by_status.get("REPAIRED", 0),
            "replaced": by_status.get("REPLACED", 0),
            "rejected": by_status.get("REJECTED", 0),
            "delivered": by_status.get("DELIVERED", 0),
        }
        return api_response(True, "RMA summary", data)
