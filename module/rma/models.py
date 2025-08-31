from django.db import models
from django.utils import timezone

class RMARequest(models.Model):
    """
    RMA Received voucher (header)
    """
    number  = models.CharField(max_length=32, unique=True)  # e.g., RMA-YYMM-000016
    date    = models.DateField(default=timezone.now)
    expected_delivery_date = models.DateField(null=True, blank=True)

    # Link to accounting.Account (customer/party); optional
    customer = models.ForeignKey(
        "accounting.Account", null=True, blank=True, on_delete=models.SET_NULL,
        limit_choices_to={"is_party": True}
    )

    # Snapshot fields (UI inputs)
    client_name    = models.CharField(max_length=120, blank=True)
    client_mobile  = models.CharField(max_length=30,  blank=True)
    client_address = models.TextField(blank=True)

    company_name    = models.CharField(max_length=120, blank=True)
    company_mobile  = models.CharField(max_length=30,  blank=True)
    company_address = models.TextField(blank=True)

    note = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self): return self.number


class RMARequestLine(models.Model):
    """
    Each defective product line
    """
    STATUS_CHOICES = [
        ("RECEIVED", "Received"),
        ("IN_PROGRESS", "In Progress"),
        ("SENT_TO_VENDOR", "Sent to Vendor"),
        ("REPAIRED", "Repaired"),
        ("REPLACED", "Replaced"),
        ("REJECTED", "Rejected"),
        ("DELIVERED", "Delivered"),
    ]

    request = models.ForeignKey(RMARequest, related_name="lines", on_delete=models.CASCADE)
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT)
    barcode = models.CharField(max_length=64, blank=True)  # optional snapshot
    serial_no = models.CharField(max_length=120, blank=True)
    problem = models.CharField(max_length=255, blank=True)

    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="RECEIVED")
    resolution_note = models.CharField(max_length=255, blank=True)
    service_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0)  # optional
    delivered_on = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["status"]), models.Index(fields=["barcode"]), models.Index(fields=["serial_no"])]
