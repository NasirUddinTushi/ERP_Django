from django.contrib import admin
from unfold.admin import ModelAdmin
from module.sales.models import (
    SaleVoucher, SaleLine,
    SaleReturnVoucher, SaleReturnLine
)

class SaleLineInline(admin.TabularInline):
    model = SaleLine
    extra = 0
    autocomplete_fields = ("product",)
    fields = ("product", "qty", "unit_rate", "amount")
    show_change_link = True

@admin.register(SaleVoucher)
class SaleVoucherAdmin(ModelAdmin):
    list_display = ("number", "date", "customer", "total_amount", "discount_amount", "cash_amount", "due_amount")
    list_filter  = ("date", "customer")
    search_fields = ("number", "customer__name")
    date_hierarchy = "date"
    autocomplete_fields = ("customer",)
    inlines = [SaleLineInline]

@admin.register(SaleLine)
class SaleLineAdmin(ModelAdmin):
    list_display  = ("voucher", "product", "qty", "unit_rate", "amount")
    search_fields = ("voucher__number", "product__name")
    autocomplete_fields = ("voucher", "product")

class SaleReturnLineInline(admin.TabularInline):
    model = SaleReturnLine
    extra = 0
    autocomplete_fields = ("product",)
    fields = ("product", "qty", "unit_rate", "amount")
    show_change_link = True

@admin.register(SaleReturnVoucher)
class SaleReturnVoucherAdmin(ModelAdmin):
    list_display = ("number", "date", "customer", "total_amount")
    list_filter  = ("date", "customer")
    search_fields = ("number", "customer__name")
    date_hierarchy = "date"
    autocomplete_fields = ("customer",)
    inlines = [SaleReturnLineInline]

@admin.register(SaleReturnLine)
class SaleReturnLineAdmin(ModelAdmin):
    list_display  = ("voucher", "product", "qty", "unit_rate", "amount")
    search_fields = ("voucher__number", "product__name")
    autocomplete_fields = ("voucher", "product")
