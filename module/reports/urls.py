from django.urls import path
from module.reports.views import (
    # Ledger
    LedgerDetailAPI, LedgerOpeningAPI, LedgerCurrentAPI,
    LedgerDatewiseBalanceAPI, LedgerGroupBalanceAPI,

    # Payment / Receipt
    PaymentVoucherAPI, PaymentListAPI, PaymentLedgerListAPI, PaymentModeListAPI,
    ReceiptVoucherAPI, ReceiptListAPI, ReceiptLedgerListAPI, ReceiptModeListAPI,

    # Purchase / Purchase Return
    PurchaseVoucherAPI, PurchaseListAPI, PurchaseLedgerListAPI, PurchaseProductReportAPI,
    PurchaseReturnListAPI,

    # Sales / Sales Return
    SalesVoucherAPI, SalesListAPI, SalesLedgerDetailAPI,
    SalesReturnVoucherAPI, SalesReturnListAPI, SalesReturnLedgerDetailAPI,
    SalesAnalysisAPI,

    # Product Info / Stock
    ProductInfoAPI, ProductPriceListAPI,
    ProductStockCurrentAPI, ProductStockCurrentValueAPI, ProductStockAPI,  # date-wise

    # Profit & Loss
    ProfitLossAPI, ProfitLossVoucherAPI, ProfitLossLedgerVoucherAPI,
    ProfitLossProductGroupAPI, ProfitLossProductAPI,
)

urlpatterns = [
    # ----- Ledger -----
    path("ledger/detail/", LedgerDetailAPI.as_view()),
    path("ledger/opening/", LedgerOpeningAPI.as_view()),
    path("ledger/current/", LedgerCurrentAPI.as_view()),
    path("ledger/datewise-balance/", LedgerDatewiseBalanceAPI.as_view()),
    path("ledger/group-balance/", LedgerGroupBalanceAPI.as_view()),

    # ----- Payment -----
    path("payment/voucher/", PaymentVoucherAPI.as_view()),
    path("payment/list/", PaymentListAPI.as_view()),
    path("payment/ledger-list/", PaymentLedgerListAPI.as_view()),
    path("payment/mode-list/", PaymentModeListAPI.as_view()),

    # ----- Receipt -----
    path("receipt/voucher/", ReceiptVoucherAPI.as_view()),
    path("receipt/list/", ReceiptListAPI.as_view()),
    path("receipt/ledger-list/", ReceiptLedgerListAPI.as_view()),
    path("receipt/mode-list/", ReceiptModeListAPI.as_view()),

    # ----- Purchase & Purchase Return -----
    path("purchase/voucher/", PurchaseVoucherAPI.as_view()),
    path("purchase/list/", PurchaseListAPI.as_view()),
    path("purchase/ledger-list/", PurchaseLedgerListAPI.as_view()),
    path("purchase/product/", PurchaseProductReportAPI.as_view()),
    path("purchase-return/list/", PurchaseReturnListAPI.as_view()),

    # ----- Sales -----
    path("sales/voucher/", SalesVoucherAPI.as_view()),                         # by Vh No
    path("sales/list/", SalesListAPI.as_view()),                               # list
    path("sales/ledger-detail/", SalesLedgerDetailAPI.as_view()),              # date-wise ledger sale voucher detail
    path("sales-return/voucher/", SalesReturnVoucherAPI.as_view()),            # by Vh No
    path("sales-return/list/", SalesReturnListAPI.as_view()),                  # list
    path("sales-return/ledger-detail/", SalesReturnLedgerDetailAPI.as_view()), # date-wise ledger sale return detail
    path("sales/analysis/", SalesAnalysisAPI.as_view()),

    # ----- Product Info / Stock -----
    path("stock/product-info/", ProductInfoAPI.as_view()),
    path("stock/product-price-list/", ProductPriceListAPI.as_view()),
    path("stock/product-current/", ProductStockCurrentAPI.as_view()),
    path("stock/product-current-value/", ProductStockCurrentValueAPI.as_view()),
    path("stock/product/", ProductStockAPI.as_view()),  # date_from/date_to or as_of

    # ----- Profit & Loss -----
    path("profit-loss/", ProfitLossAPI.as_view()),                    # generic P&L (income vs expense)
    path("profit-loss/voucher/", ProfitLossVoucherAPI.as_view()),     # voucher-wise gross profit
    path("profit-loss/ledger-voucher/", ProfitLossLedgerVoucherAPI.as_view()),
    path("profit-loss/product-group/", ProfitLossProductGroupAPI.as_view()),
    path("profit-loss/product/", ProfitLossProductAPI.as_view()),
]
