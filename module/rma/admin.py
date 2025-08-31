from django.contrib import admin
from unfold.admin import ModelAdmin
from module.rma.models import RMARequest, RMARequestLine

class RMARequestLineInline(admin.TabularInline):
    model = RMARequestLine
    extra = 0
    autocomplete_fields = ("product",)
    fields = ("product", "barcode", "serial_no", "problem", "status", "service_fee", "delivered_on")
    show_change_link = True

@admin.register(RMARequest)
class RMARequestAdmin(ModelAdmin):
    list_display  = ("number", "date", "customer", "client_name", "expected_delivery_date")
    list_filter   = ("date",)
    search_fields = ("number", "client_name", "client_mobile")
    date_hierarchy = "date"
    autocomplete_fields = ("customer",)
    inlines = [RMARequestLineInline]

@admin.register(RMARequestLine)
class RMARequestLineAdmin(ModelAdmin):
    list_display  = ("request", "product", "serial_no", "status", "service_fee")
    list_filter   = ("status",)
    search_fields = ("request__number", "product__name", "serial_no", "barcode")
    autocomplete_fields = ("request", "product")
