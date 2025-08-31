from django.contrib import admin
from unfold.admin import ModelAdmin
from module.products.models import (
    ProductGroup, Brand, Unit, Product, ProductPriceHistory
)

@admin.register(ProductGroup)
class ProductGroupAdmin(ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)

@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)

@admin.register(Unit)
class UnitAdmin(ModelAdmin):
    list_display = ("id", "name", "symbol")
    search_fields = ("name", "symbol")

class ProductPriceHistoryInline(admin.TabularInline):
    model = ProductPriceHistory
    extra = 0
    fields = ("old_purchase_rate","new_purchase_rate",
              "old_sale_rate","new_sale_rate","reason","changed_at")
    readonly_fields = ("changed_at",)

@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display  = (
        "id","name","sku","group","brand","uom",
        "purchase_rate","sale_rate","barcode",
        "warranty_supported","warranty_days","is_active"
    )
    list_filter   = ("group","brand","uom","is_active","warranty_supported")
    search_fields = ("name","sku","barcode")
    autocomplete_fields = ("group","brand","uom")
    readonly_fields = ("created_at","updated_at")
    inlines = [ProductPriceHistoryInline]


# 👉 NEW: register the history model
@admin.register(ProductPriceHistory)
class ProductPriceHistoryAdmin(ModelAdmin):
    list_display = (
        "id", "product", "old_purchase_rate", "new_purchase_rate",
        "old_sale_rate", "new_sale_rate", "reason", "changed_at"
    )
    search_fields = ("product__name", "product__sku", "reason")
    list_filter = ("changed_at", "product__brand", "product__group")
    autocomplete_fields = ("product",)
    readonly_fields = ("changed_at",)
