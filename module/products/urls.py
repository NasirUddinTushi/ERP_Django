from django.urls import path
from module.products.views import (
    GroupListCreateAPI, GroupDetailAPI,
    BrandListCreateAPI, BrandDetailAPI,
    UnitListCreateAPI, UnitDetailAPI,
    ProductListCreateAPI, ProductDetailAPI,
    ProductPriceHistoryAPI, ProductBulkPriceUpdateAPI,
    ProductBarcodeAPI
)

urlpatterns = [
    # Groups / Brands / Units
    path("groups/", GroupListCreateAPI.as_view()),
    path("groups/<int:pk>/", GroupDetailAPI.as_view()),
    path("brands/", BrandListCreateAPI.as_view()),
    path("brands/<int:pk>/", BrandDetailAPI.as_view()),
    path("units/", UnitListCreateAPI.as_view()),
    path("units/<int:pk>/", UnitDetailAPI.as_view()),

    # Products (items)
    path("items/", ProductListCreateAPI.as_view()),
    path("items/<int:pk>/", ProductDetailAPI.as_view()),
    path("items/<int:pk>/price-history/", ProductPriceHistoryAPI.as_view()),
    path("items/bulk-update-price/", ProductBulkPriceUpdateAPI.as_view()),
    path("items/barcode/<str:code>/", ProductBarcodeAPI.as_view()),
]
