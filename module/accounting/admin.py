from django.contrib import admin
from unfold.admin import ModelAdmin
from module.accounting.models import (
    AccountGroup, Account, Journal, JournalEntry, JournalLine
)

@admin.register(AccountGroup)
class AccountGroupAdmin(ModelAdmin):
    list_display = ("id", "name", "type")
    list_filter  = ("type",)
    search_fields = ("name",)

@admin.register(Account)
class AccountAdmin(ModelAdmin):
    list_display  = ("id", "code", "name", "group", "is_party", "is_cash_bank")
    list_filter   = ("group", "is_party", "is_cash_bank")
    search_fields = ("code", "name")
    autocomplete_fields = ("group",)

class JournalLineInline(admin.TabularInline):
    model = JournalLine
    extra = 0
    autocomplete_fields = ("account",)
    fields = ("account", "debit", "credit")
    show_change_link = True

@admin.register(Journal)
class JournalAdmin(ModelAdmin):
    list_display = ("id", "code", "name", "type")
    list_filter  = ("type",)
    search_fields = ("code", "name")

@admin.register(JournalEntry)
class JournalEntryAdmin(ModelAdmin):
    list_display  = ("voucher_no", "date", "journal", "voucher_type", "status")
    list_filter   = ("journal", "voucher_type", "status", "date")
    search_fields = ("voucher_no", "narration")
    date_hierarchy = "date"
    autocomplete_fields = ("journal",)
    inlines = [JournalLineInline]

@admin.register(JournalLine)
class JournalLineAdmin(ModelAdmin):
    list_display  = ("entry", "account", "debit", "credit")
    list_filter   = ("entry__date", "account__group")
    search_fields = ("entry__voucher_no", "account__name")
    autocomplete_fields = ("entry", "account")
