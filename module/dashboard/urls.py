from django.urls import path
from django.views.generic import TemplateView
from module.dashboard.views import (
    KPIsAPI, TimeSeriesAPI, TopProductsAPI, TopCustomersAPI,
    CashBankBalanceAPI, ReceivablesPayablesAPI,
    StockAlertsAPI, TodayActivityAPI, PLSummaryAPI,
)

urlpatterns = [
    #Page(UI)
    path("", TemplateView.as_view(template_name="dashboard/index.html"), name="dashboard"),

    #ApIs
    path("kpis/", KPIsAPI.as_view()),
    path("timeseries/", TimeSeriesAPI.as_view()),
    path("top-products/", TopProductsAPI.as_view()),
    path("top-customers/", TopCustomersAPI.as_view()),
    path("cash-bank-balance/", CashBankBalanceAPI.as_view()),
    path("receivables-payables/", ReceivablesPayablesAPI.as_view()),
    path("stock-alerts/", StockAlertsAPI.as_view()),
    path("today/", TodayActivityAPI.as_view()),
    path("pl-summary/", PLSummaryAPI.as_view()),
]
