from django.db import models
from django.utils import timezone

class PurchaseVoucher(models.Model):
    STATUS = [("DRAFT","Draft"),("POSTED","Posted"),("CANCELLED","Cancelled")]
    number = models.CharField(max_length=32, unique=True)           # e.g., P-2508-00001
    date   = models.DateField(default=timezone.now)
    supplier = models.ForeignKey("accounting.Account", on_delete=models.PROTECT, limit_choices_to={"is_party": True})
    notes  = models.CharField(max_length=255, blank=True)

    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    paid_amount  = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    due_amount   = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    status = models.CharField(max_length=10, choices=STATUS, default="POSTED")  # আমরা create-এ POSTED করে দিচ্ছি
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self): return self.number

class PurchaseLine(models.Model):
    voucher = models.ForeignKey(PurchaseVoucher, related_name="lines", on_delete=models.CASCADE)
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT)
    qty     = models.DecimalField(max_digits=12, decimal_places=2)
    unit_rate = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=14, decimal_places=2)

class PurchaseReturnVoucher(models.Model):
    STATUS = [("POSTED","Posted"),("CANCELLED","Cancelled")]
    number = models.CharField(max_length=32, unique=True)           # e.g., PR-2508-00001
    date   = models.DateField(default=timezone.now)
    supplier = models.ForeignKey("accounting.Account", on_delete=models.PROTECT, limit_choices_to={"is_party": True})
    notes  = models.CharField(max_length=255, blank=True)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=STATUS, default="POSTED")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self): return self.number

class PurchaseReturnLine(models.Model):
    voucher = models.ForeignKey(PurchaseReturnVoucher, related_name="lines", on_delete=models.CASCADE)
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT)
    qty     = models.DecimalField(max_digits=12, decimal_places=2)
    unit_rate = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
