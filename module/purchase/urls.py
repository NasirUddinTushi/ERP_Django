from django.urls import path
from module.purchase.views import (
    PurchaseListCreateAPI, PurchaseDetailAPI, PurchaseSummaryAPI,
    PurchaseReturnListCreateAPI, PurchaseReturnDetailAPI, PurchaseReturnSummaryAPI
)

urlpatterns = [
    # Purchase
    path("vouchers/", PurchaseListCreateAPI.as_view()),          # GET list, POST create+post
    path("vouchers/<int:pk>/", PurchaseDetailAPI.as_view()),     # GET detail
    path("vouchers/summary/", PurchaseSummaryAPI.as_view()),     # dashboard cards

    # Purchase Return
    path("returns/", PurchaseReturnListCreateAPI.as_view()),     # GET list, POST create+post
    path("returns/<int:pk>/", PurchaseReturnDetailAPI.as_view()),
    path("returns/summary/", PurchaseReturnSummaryAPI.as_view()),
]
