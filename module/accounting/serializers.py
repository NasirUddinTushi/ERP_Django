from rest_framework import serializers
from module.accounting.models import AccountGroup, Account, JournalEntry, JournalLine

class AccountGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountGroup
        fields = ["id","name","type","parent"]

class AccountSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(source="group.name", read_only=True)
    class Meta:
        model = Account
        fields = [
            "id","code","name","group","group_name","mobile","email","address",
            "is_cash_bank","is_party",
            "opening_balance","opening_balance_type","opening_date",
            "active"
        ]

class JournalLineSerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source="account.name", read_only=True)
    class Meta:
        model = JournalLine
        fields = ["id","account","account_name","partner","debit","credit"]

class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True, read_only=True)
    journal_name = serializers.CharField(source="journal.name", read_only=True)
    class Meta:
        model = JournalEntry
        fields = ["id","voucher_no","date","journal","journal_name","voucher_type","narration","status","lines"]

# ---- Payment/Receipt payload
class PaymentReceiptSerializer(serializers.Serializer):
    date = serializers.DateField()
    journal = serializers.IntegerField()              # CASH or BANK journal id
    payment_mode_account = serializers.IntegerField() # Ledger id (Cash/Bank) -> UI: Payment Mode | Balance
    party_account = serializers.IntegerField()        # Ledger id -> UI: Ledger Name
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    note   = serializers.CharField(required=False, allow_blank=True)
