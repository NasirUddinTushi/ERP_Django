from django.db import models
from django.utils import timezone

class SaleVoucher(models.Model):
    STATUS = [("POSTED","Posted"),("CANCELLED","Cancelled")]
    number = models.CharField(max_length=32, unique=True)  # SL-YYMM-#####
    date   = models.DateField(default=timezone.now)
    customer = models.ForeignKey("accounting.Account", on_delete=models.PROTECT, limit_choices_to={"is_party": True})
    notes  = models.CharField(max_length=255, blank=True)

    total_amount    = models.DecimalField(max_digits=14, decimal_places=2, default=0)   # sum(qty*rate)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)   # order-level
    cash_amount     = models.DecimalField(max_digits=14, decimal_places=2, default=0)   # paid now
    due_amount      = models.DecimalField(max_digits=14, decimal_places=2, default=0)   # net - cash

    status = models.CharField(max_length=10, choices=STATUS, default="POSTED")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self): return self.number

class SaleLine(models.Model):
    voucher = models.ForeignKey(SaleVoucher, related_name="lines", on_delete=models.CASCADE)
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT)
    qty       = models.DecimalField(max_digits=12, decimal_places=2)
    unit_rate = models.DecimalField(max_digits=12, decimal_places=2)
    amount    = models.DecimalField(max_digits=14, decimal_places=2)  # qty*rate

class SaleReturnVoucher(models.Model):
    STATUS = [("POSTED","Posted"),("CANCELLED","Cancelled")]
    number = models.CharField(max_length=32, unique=True)  # SR-YYMM-#####
    date   = models.DateField(default=timezone.now)
    customer = models.ForeignKey("accounting.Account", on_delete=models.PROTECT, limit_choices_to={"is_party": True})
    notes  = models.CharField(max_length=255, blank=True)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=STATUS, default="POSTED")
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.number

class SaleReturnLine(models.Model):
    voucher = models.ForeignKey(SaleReturnVoucher, related_name="lines", on_delete=models.CASCADE)
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT)
    qty       = models.DecimalField(max_digits=12, decimal_places=2)
    unit_rate = models.DecimalField(max_digits=12, decimal_places=2)
    amount    = models.DecimalField(max_digits=14, decimal_places=2)
