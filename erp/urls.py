from django.contrib import admin
from django.urls import path, include
from module.dashboard.admin_views import dashboard_admin_view, reports_admin_view


urlpatterns = [

    path("admin/dashboard/", dashboard_admin_view, name="erp_admin_dashboard"),
    path("admin/reports/",   reports_admin_view,   name="erp_admin_reports"),
    path("admin/", admin.site.urls),
    path("api/products/", include("module.products.urls")),
    path("api/purchase/", include("module.purchase.urls")),
    path("api/accounting/", include("module.accounting.urls")),
    path("api/sales/", include("module.sales.urls")),
    path("api/rma/", include("module.rma.urls")),
    path("api/reports/", include("module.reports.urls")),
    path("api/users/", include("module.users.urls")),

    path("dashboard/", include("module.dashboard.urls")), #UI
    path("api/dashboard/", include("module.dashboard.urls")),
]
