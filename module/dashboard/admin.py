from django.contrib import admin
from django.urls import path
from module.dashboard.admin_views import dashboard_admin_view

# keep original then extend
_original_get_urls = admin.site.get_urls
def _get_urls():
    urls = _original_get_urls()
    my = [path("dashboard/", dashboard_admin_view, name="erp_admin_dashboard")]
    return my + urls
admin.site.get_urls = _get_urls
