from django.apps import AppConfig

class DashboardConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "module.dashboard"
    label = "dashboard"

    def ready(self):
        
        from django.contrib import admin
        from django.urls import path
        from .admin_views import dashboard_admin_view

        # একবারই প্যাচ করব
        if not getattr(admin.site, "_erp_dashboard_urls_patched", False):
            original_get_urls = admin.site.get_urls

            def get_urls():
                urls = original_get_urls()
                my = [path("dashboard/", dashboard_admin_view, name="erp_admin_dashboard")]
                return my + urls

            admin.site.get_urls = get_urls
            admin.site._erp_dashboard_urls_patched = True
