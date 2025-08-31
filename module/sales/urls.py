from django.urls import path
from module.sales.views import (
    SaleListCreateAPI, SaleDetailAPI, SaleSummaryAPI,
    SaleReturnListCreateAPI, SaleReturnDetailAPI, SaleReturnSummaryAPI
)

urlpatterns = [
    # Sales
    path("vouchers/", SaleListCreateAPI.as_view()),
    path("vouchers/<int:pk>/", SaleDetailAPI.as_view()),
    path("vouchers/summary/", SaleSummaryAPI.as_view()),

    # Sales Return
    path("returns/", SaleReturnListCreateAPI.as_view()),
    path("returns/<int:pk>/", SaleReturnDetailAPI.as_view()),
    path("returns/summary/", SaleReturnSummaryAPI.as_view()),
]
