from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.template.response import TemplateResponse

@staff_member_required
def dashboard_admin_view(request):
    ctx = admin.site.each_context(request)
    ctx["title"] = "Dashboard"
    return TemplateResponse(request, "admin/dashboard.html", ctx)

@staff_member_required
def reports_admin_view(request):
    ctx = admin.site.each_context(request)
    ctx["title"] = "Reports"
    return TemplateResponse(request, "admin/reports/index.html", ctx)