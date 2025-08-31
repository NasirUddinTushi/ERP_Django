from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError

# ---- Ledger Group (a.k.a Account Group)
class AccountGroup(models.Model):
    TYPE_CHOICES = [
        ("ASSET","Asset"), ("LIABILITY","Liability"), ("EQUITY","Equity"),
        ("INCOME","Income"), ("EXPENSE","Expense")
    ]
    name = models.CharField(max_length=120, unique=True)
    type = models.CharField(max_length=10, choices=TYPE_CHOICES, default="ASSET")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL)
    def __str__(self): return self.name

# ---- Ledger (a.k.a Account)
class Account(models.Model):
    code   = models.CharField(max_length=20, unique=True)          # UI: Code
    name   = models.CharField(max_length=180)                       # UI: Ledger Name
    group  = models.ForeignKey(AccountGroup, on_delete=models.PROTECT, related_name="accounts")
    mobile = models.CharField(max_length=30, blank=True)
    email  = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    # Flags to identify Cash/Bank or Party ledgers (for dropdowns)
    is_cash_bank = models.BooleanField(default=False)
    is_party     = models.BooleanField(default=False)

    # Opening figure from UI: Open Amount + Open Date
    opening_balance      = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    opening_balance_type = models.CharField(max_length=2, choices=[("DR","Dr"),("CR","Cr")], default="DR")
    opening_date         = models.DateField(null=True, blank=True)

    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def clean(self):
        if self.opening_balance and not self.opening_date:
            raise ValidationError("Opening balance দিলে Opening date লাগবে।")

    def __str__(self): return f"{self.code} - {self.name}"

# ---- Journal / Voucher
class Journal(models.Model):
    TYPE_CHOICES = [("CASH","Cash"),("BANK","Bank"),("GENERAL","General"),("SALES","Sales"),("PURCHASE","Purchase")]
    code = models.CharField(max_length=10, unique=True)  # e.g., CASH/BANK/GEN
    name = models.CharField(max_length=120)
    type = models.CharField(max_length=10, choices=TYPE_CHOICES, default="GENERAL")
    def __str__(self): return f"{self.code} - {self.name}"

class JournalEntry(models.Model):
    VOUCHER_CHOICES = [("PAYMENT","Payment"),("RECEIPT","Receipt"),("JOURNAL","Journal")]
    STATUS_CHOICES  = [("DRAFT","Draft"),("POSTED","Posted"),("CANCELLED","Cancelled")]

    voucher_no  = models.CharField(max_length=32, unique=True)     # UI: Vh No
    date        = models.DateField(default=timezone.now)            # UI: Vh Date
    journal     = models.ForeignKey(Journal, on_delete=models.PROTECT)
    voucher_type = models.CharField(max_length=10, choices=VOUCHER_CHOICES)
    narration   = models.CharField(max_length=255, blank=True)
    status      = models.CharField(max_length=10, choices=STATUS_CHOICES, default="DRAFT")

    created_at  = models.DateTimeField(auto_now_add=True)

    def __str__(self): return f"{self.voucher_no} ({self.voucher_type})"

class JournalLine(models.Model):
    entry   = models.ForeignKey(JournalEntry, related_name="lines", on_delete=models.CASCADE)
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    partner = models.ForeignKey(Account, null=True, blank=True, on_delete=models.SET_NULL, related_name="as_partner")
    debit   = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    credit  = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        indexes = [models.Index(fields=["account"])]
