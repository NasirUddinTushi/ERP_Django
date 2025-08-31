from django.urls import path
from module.accounting.views import (
    GroupListCreateAPI, GroupDetailAPI,
    LedgerListCreateAPI, LedgerDetailAPI, LedgerBalanceAPI,
    PaymentVoucherAPI, ReceiptVoucherAPI, CashBookAPI
)

urlpatterns = [
    # Groups
    path("groups/", GroupListCreateAPI.as_view()),
    path("groups/<int:pk>/", GroupDetailAPI.as_view()),

    # Ledgers
    path("ledgers/", LedgerListCreateAPI.as_view()),
    path("ledgers/<int:pk>/", LedgerDetailAPI.as_view()),
    path("ledgers/<int:pk>/balance/", LedgerBalanceAPI.as_view()),

    # Vouchers
    path("vouchers/payment/",  PaymentVoucherAPI.as_view()),
    path("vouchers/receipt/",  ReceiptVoucherAPI.as_view()),

    # Cash Register
    path("cashbook/", CashBookAPI.as_view()),
]
