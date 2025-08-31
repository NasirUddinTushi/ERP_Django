from decimal import Decimal
from datetime import date, timedelta
from django.db.models import Sum, F
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

# cross-app models
from module.sales.models import SaleVoucher, SaleLine, SaleReturnVoucher
from module.purchase.models import PurchaseVoucher, PurchaseLine, PurchaseReturnVoucher
from module.accounting.models import Account, JournalEntry, JournalLine
from module.products.models import Product

# ---------- helpers ----------
def api_response(success=True, message="", data=None, status_code=200, **meta):
    body = {"success": success, "message": message, "data": data, "timestamp": timezone.now().isoformat()}
    if meta: body["meta"] = meta
    return Response(body, status=status_code)

def _dr(amount): return Decimal(amount or 0)
def _cr(amount): return Decimal(amount or 0)

def _sum(qs, field):
    return qs.aggregate(v=Coalesce(Sum(field), 0))["v"]

def _today_range():
    t = date.today()
    return t, t

def _month_ago(months=12):
    today = date.today()
    y = today.year
    m = today.month - (months-1)
    while m <= 0:
        m += 12; y -= 1
    return date(y, m, 1)

# ----- stock helpers (same idea as reports) -----
def _stock_components(df=None, dt=None, as_of=None):
    def _range(qs, field):
        if as_of:
            return qs.filter(**{f"{field}__lte": as_of})
        if df: qs = qs.filter(**{f"{field}__gte": df})
        if dt: qs = qs.filter(**{f"{field}__lte": dt})
        return qs
    pin  = _range(PurchaseLine.objects.select_related("voucher"), "voucher__date")
    sout = _range(SaleLine.objects.select_related("voucher"),    "voucher__date")
    prt  = _range(PurchaseReturnVoucher.objects.select_related("supplier"), "date")
    srt  = _range(SaleReturnVoucher.objects.select_related("customer"), "date")
    agg = lambda q: {a["product_id"]: Decimal(a["qty"]) for a in q.values("product_id").annotate(qty=Coalesce(Sum("qty"),0))}
    return agg(pin), agg(sout), agg(prt), agg(srt)

# ===================== APIs =====================

class KPIsAPI(APIView):
    """
    ড্যাশবোর্ডের টপ কার্ডস:
    - total_sales, total_purchase, total_receipts, total_payments (date range)
    - total_due_sales, total_due_purchase
    - today counters
    Query: ?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD  (না দিলে চলতি মাস)
    """
    permission_classes = [IsAuthenticated]
    def get(self, request):
        df = request.GET.get("date_from")
        dt = request.GET.get("date_to")
        if not df or not dt:
            # চলতি মাস default
            first = date.today().replace(day=1)
            df, dt = str(first), str(date.today())

        sales_qs   = SaleVoucher.objects.filter(date__gte=df, date__lte=dt)
        purch_qs   = PurchaseVoucher.objects.filter(date__gte=df, date__lte=dt)
        recv_qs    = JournalEntry.objects.filter(voucher_type="RECEIPT", status="POSTED", date__gte=df, date__lte=dt)
        pay_qs     = JournalEntry.objects.filter(voucher_type="PAYMENT", status="POSTED", date__gte=df, date__lte=dt)

        kpis = {
            "total_sales_amount":      str(_sum(sales_qs, "total_amount")),
            "total_sales_cash":        str(_sum(sales_qs, "cash_amount")),
            "total_sales_discount":    str(_sum(sales_qs, "discount_amount")),
            "total_sales_due":         str(_sum(sales_qs, "due_amount")),
            "total_sales_vouchers":    sales_qs.count(),

            "total_purchase_amount":   str(_sum(purch_qs, "total_amount")),
            "total_purchase_paid":     str(_sum(purch_qs, "paid_amount")),
            "total_purchase_due":      str(_sum(purch_qs, "due_amount")),
            "total_purchase_vouchers": purch_qs.count(),
        }

        # receipts/payments amount from JournalLine
        recv_amt = _sum(JournalLine.objects.filter(entry__in=recv_qs), F("debit") - F("credit"))
        pay_amt  = _sum(JournalLine.objects.filter(entry__in=pay_qs),  F("debit") - F("credit"))
        kpis.update({
            "total_receipts": str(recv_amt if recv_amt >= 0 else -recv_amt),
            "total_payments": str(pay_amt if pay_amt >= 0 else -pay_amt),
        })

        # today snapshot
        t0, t1 = _today_range()
        today_sales   = SaleVoucher.objects.filter(date__range=(t0, t1)).count()
        today_purch   = PurchaseVoucher.objects.filter(date__range=(t0, t1)).count()
        today_receipt = JournalEntry.objects.filter(date__range=(t0, t1), voucher_type="RECEIPT", status="POSTED").count()
        today_payment = JournalEntry.objects.filter(date__range=(t0, t1), voucher_type="PAYMENT", status="POSTED").count()

        kpis["today"] = {
            "sales": today_sales, "purchase": today_purch,
            "receipts": today_receipt, "payments": today_payment
        }
        return api_response(True, "Dashboard KPIs", kpis)

class TimeSeriesAPI(APIView):
    """শেষ N মাসের Sales vs Purchase বার চার্ট। ?months=12"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        months = int(request.GET.get("months", 12))
        start  = _month_ago(months)

        sales = (SaleVoucher.objects.filter(date__gte=start)
                    .annotate(month=TruncMonth("date"))
                    .values("month").annotate(amount=Coalesce(Sum("total_amount"), 0))
                    .order_by("month"))
        purch = (PurchaseVoucher.objects.filter(date__gte=start)
                    .annotate(month=TruncMonth("date"))
                    .values("month").annotate(amount=Coalesce(Sum("total_amount"), 0))
                    .order_by("month"))
        # normalize to month->amount dict, then emit aligned array
        s_map = {r["month"].strftime("%Y-%m"): str(r["amount"]) for r in sales}
        p_map = {r["month"].strftime("%Y-%m"): str(r["amount"]) for r in purch}

        # build last 'months' labels
        labels, s_vals, p_vals = [], [], []
        cur = date.today().replace(day=1)
        seq = []
        for _ in range(months):
            seq.append(cur)
            # previous month
            m = cur.month - 1; y = cur.year
            if m == 0: m=12; y-=1
            cur = date(y, m, 1)
        seq = list(reversed(seq))
        for d in seq:
            key = d.strftime("%Y-%m")
            labels.append(key)
            s_vals.append(s_map.get(key, "0"))
            p_vals.append(p_map.get(key, "0"))

        return api_response(True, "Sales vs Purchase (monthly)", {
            "labels": labels, "sales": s_vals, "purchase": p_vals
        })

class TopProductsAPI(APIView):
    """Top N products by sales amount. ?limit=10&brand=&group="""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        limit = int(request.GET.get("limit", 10))
        qs = SaleLine.objects.select_related("product","voucher")
        if bid := request.GET.get("brand"): qs = qs.filter(product__brand_id=bid)
        if gid := request.GET.get("group"): qs = qs.filter(product__group_id=gid)
        if df := request.GET.get("date_from"): qs = qs.filter(voucher__date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(voucher__date__lte=dt)

        rows = (qs.values("product_id", "product__name")
                  .annotate(qty=Coalesce(Sum("qty"),0), amount=Coalesce(Sum("amount"),0))
                  .order_by("-amount")[:limit])
        data = [{"product": r["product_id"], "product_name": r["product__name"],
                 "qty": str(r["qty"]), "amount": str(r["amount"])} for r in rows]
        return api_response(True, "Top products", data)

class TopCustomersAPI(APIView):
    """Top N customers by sales. ?limit=10&group=&date_from=&date_to="""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        limit = int(request.GET.get("limit", 10))
        qs = SaleVoucher.objects.all()
        if gid := request.GET.get("group"): qs = qs.filter(customer__group_id=gid)
        if df := request.GET.get("date_from"): qs = qs.filter(date__gte=df)
        if dt := request.GET.get("date_to"):   qs = qs.filter(date__lte=dt)
        rows = (qs.values("customer_id","customer__name")
                  .annotate(amount=Coalesce(Sum("total_amount"),0))
                  .order_by("-amount")[:limit])
        data = [{"customer":r["customer_id"],"customer_name":r["customer__name"],"amount":str(r["amount"])} for r in rows]
        return api_response(True, "Top customers", data)

class CashBankBalanceAPI(APIView):
    """Cash & Bank balances (is_cash_bank=True). as_of=YYYY-MM-DD"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        as_of = request.GET.get("as_of")
        out = []
        for acc in Account.objects.filter(is_cash_bank=True).order_by("name"):
            q = JournalLine.objects.filter(account=acc, entry__status="POSTED")
            if as_of: q = q.filter(entry__date__lte=as_of)
            agg = q.aggregate(dr=Coalesce(Sum("debit"),0), cr=Coalesce(Sum("credit"),0))
            bal = Decimal(agg["dr"]) - Decimal(agg["cr"])
            out.append({"account": acc.id, "account_name": acc.name,
                        "balance": str(abs(bal)), "nature": "DR" if bal >= 0 else "CR"})
        return api_response(True, "Cash & Bank balance", out)

class ReceivablesPayablesAPI(APIView):
    """
    Outstanding dues:
      - Receivables: customers (is_party=True & type=ASSET/DEBTORS ধরে)
      - Payables: suppliers (is_party=True & type=LIABILITY/CREDITORS ধরে)
    Query: ?limit=10&as_of=YYYY-MM-DD
    """
    permission_classes = [IsAuthenticated]
    def get(self, request):
        limit = int(request.GET.get("limit", 10))
        as_of = request.GET.get("as_of")

        parties = Account.objects.filter(is_party=True)
        rece = []
        pay  = []
        for acc in parties:
            q = JournalLine.objects.filter(account=acc, entry__status="POSTED")
            if as_of: q = q.filter(entry__date__lte=as_of)
            agg = q.aggregate(dr=Coalesce(Sum("debit"),0), cr=Coalesce(Sum("credit"),0))
            bal = Decimal(agg["dr"]) - Decimal(agg["cr"])
            # ধরা হলো: Customer (debtors) → DR balance = receivable, Supplier (creditors) → CR balance = payable
            if bal > 0:
                rece.append({"ledger":acc.id,"ledger_name":acc.name,"amount":str(bal)})
            elif bal < 0:
                pay.append({"ledger":acc.id,"ledger_name":acc.name,"amount":str(-bal)})
        rece = sorted(rece, key=lambda x: Decimal(x["amount"]), reverse=True)[:limit]
        pay  = sorted(pay,  key=lambda x: Decimal(x["amount"]), reverse=True)[:limit]
        return api_response(True, "Receivables & Payables", {"receivables": rece, "payables": pay})

class StockAlertsAPI(APIView):
    """Low stock alerts. ?threshold=5&group=&brand="""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        threshold = Decimal(request.GET.get("threshold", 5))
        prods = Product.objects.all()
        if gid := request.GET.get("group"): prods = prods.filter(group_id=gid)
        if bid := request.GET.get("brand"): prods = prods.filter(brand_id=bid)

        pin,sout,prt,srt = _stock_components(as_of=request.GET.get("as_of"))
        rows=[]
        for p in prods:
            qty = pin.get(p.id,0) - prt.get(p.id,0) - sout.get(p.id,0) + srt.get(p.id,0)
            if Decimal(qty) <= threshold:
                rows.append({"product":p.id,"product_name":p.name,"stock_qty":str(qty),"threshold":str(threshold)})
        return api_response(True, "Low stock alerts", rows)

class TodayActivityAPI(APIView):
    """আজকের দ্রুত সারাংশ"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        t0, t1 = _today_range()
        sales   = list(SaleVoucher.objects.filter(date__range=(t0,t1)).order_by("-id").values("number","total_amount")[:5])
        purch   = list(PurchaseVoucher.objects.filter(date__range=(t0,t1)).order_by("-id").values("number","total_amount")[:5])
        receipt = list(JournalEntry.objects.filter(date__range=(t0,t1), voucher_type="RECEIPT", status="POSTED").values("voucher_no","narration")[:5])
        payment = list(JournalEntry.objects.filter(date__range=(t0,t1), voucher_type="PAYMENT", status="POSTED").values("voucher_no","narration")[:5])
        return api_response(True, "Today activity", {
            "sales": sales, "purchase": purch, "receipts": receipt, "payments": payment
        })

class PLSummaryAPI(APIView):
    """চলতি মাস/রেঞ্জের Net P&L (income-expense) + quick gross profit (simple cost)"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        df = request.GET.get("date_from"); dt = request.GET.get("date_to")
        if not df or not dt:
            first = date.today().replace(day=1)
            df, dt = str(first), str(date.today())

        # accounting থেকে income/expense
        jl = JournalLine.objects.select_related("account","entry").filter(entry__status="POSTED", entry__date__gte=df, entry__date__lte=dt)
        inc = _sum(jl.filter(account__group__type="INCOME"), F("credit") - F("debit"))
        exp = _sum(jl.filter(account__group__type="EXPENSE"), F("debit") - F("credit"))

        # simple gross profit = sales - (qty * product.purchase_rate)
        sl = SaleLine.objects.select_related("voucher","product").filter(voucher__date__gte=df, voucher__date__lte=dt)
        sales_amt = _sum(sl, "amount")
        cost_amt  = _sum(sl, F("qty") * F("product__purchase_rate"))
        gross = Decimal(sales_amt) - Decimal(cost_amt)

        return api_response(True, "P&L summary", {
            "income": str(inc), "expense": str(exp), "net_profit": str(Decimal(inc) - Decimal(exp)),
            "sales": str(sales_amt), "gross_cost": str(cost_amt), "gross_profit": str(gross)
        })
