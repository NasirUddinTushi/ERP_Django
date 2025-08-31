from django.contrib import admin
from unfold.admin import ModelAdmin
from module.purchase.models import (
    PurchaseVoucher, PurchaseLine,
    PurchaseReturnVoucher, PurchaseReturnLine
)

class PurchaseLineInline(admin.TabularInline):
    model = PurchaseLine
    extra = 0
    autocomplete_fields = ("product",)
    fields = ("product", "qty", "unit_rate", "amount")
    show_change_link = True

@admin.register(PurchaseVoucher)
class PurchaseVoucherAdmin(ModelAdmin):
    list_display = ("number", "date", "supplier", "total_amount", "paid_amount", "due_amount")
    list_filter  = ("date", "supplier")
    search_fields = ("number", "supplier__name")
    date_hierarchy = "date"
    autocomplete_fields = ("supplier",)
    inlines = [PurchaseLineInline]

@admin.register(PurchaseLine)
class PurchaseLineAdmin(ModelAdmin):
    list_display  = ("voucher", "product", "qty", "unit_rate", "amount")
    search_fields = ("voucher__number", "product__name")
    autocomplete_fields = ("voucher", "product")

class PurchaseReturnLineInline(admin.TabularInline):
    model = PurchaseReturnLine
    extra = 0
    autocomplete_fields = ("product",)
    fields = ("product", "qty", "unit_rate", "amount")
    show_change_link = True

@admin.register(PurchaseReturnVoucher)
class PurchaseReturnVoucherAdmin(ModelAdmin):
    list_display = ("number", "date", "supplier", "total_amount")
    list_filter  = ("date", "supplier")
    search_fields = ("number", "supplier__name")
    date_hierarchy = "date"
    autocomplete_fields = ("supplier",)
    inlines = [PurchaseReturnLineInline]

@admin.register(PurchaseReturnLine)
class PurchaseReturnLineAdmin(ModelAdmin):
    list_display  = ("voucher", "product", "qty", "unit_rate", "amount")
    search_fields = ("voucher__number", "product__name")
    autocomplete_fields = ("voucher", "product")
