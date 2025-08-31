from django.db import models
from django.utils.timezone import now
from django.core.exceptions import ValidationError
from django.db.models.signals import pre_save
from django.dispatch import receiver
import uuid

class ProductGroup(models.Model):
    name = models.CharField(max_length=120, unique=True)
    def __str__(self): return self.name

class Brand(models.Model):
    name = models.CharField(max_length=120, unique=True)
    def __str__(self): return self.name

class Unit(models.Model):
    name = models.CharField(max_length=60, unique=True)
    symbol = models.CharField(max_length=16, blank=True)
    def __str__(self): return self.name

class Product(models.Model):
    group = models.ForeignKey(ProductGroup, on_delete=models.PROTECT, related_name="products")
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=180)
    sku = models.CharField(max_length=64, unique=True)
    uom = models.ForeignKey(Unit, on_delete=models.PROTECT)

    purchase_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sale_rate     = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    warranty_supported = models.BooleanField(default=False)
    warranty_days      = models.PositiveIntegerField(default=0)

    open_date = models.DateField(default=now)
    barcode   = models.CharField(max_length=32, unique=True, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["barcode"]),
            models.Index(fields=["brand", "group"]),
        ]
        unique_together = [("group", "brand", "name")]

    def clean(self):
        if self.warranty_supported and self.warranty_days == 0:
            raise ValidationError("Warranty supported হলে warranty_days > 0 দিতে হবে।")
        if not self.warranty_supported:
            self.warranty_days = 0

    def __str__(self): return f"{self.name} ({self.sku})"

@receiver(pre_save, sender=Product)
def _ensure_barcode(sender, instance, **kwargs):
    if not instance.barcode:
        instance.barcode = uuid.uuid4().hex[:12].upper()

class ProductPriceHistory(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="price_history")
    old_sale_rate     = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    new_sale_rate     = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    old_purchase_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    new_purchase_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    reason     = models.CharField(max_length=255, blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at"]
