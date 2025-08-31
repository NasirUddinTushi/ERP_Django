from django.urls import path
from module.rma.views import (
    RMAListCreateAPI, RMADetailAPI, RMALineStatusAPI, RMASummaryAPI
)

urlpatterns = [
    path("receipts/", RMAListCreateAPI.as_view()),               # GET list, POST create
    path("receipts/<int:pk>/", RMADetailAPI.as_view()),          # GET detail
    path("receipts/<int:pk>/status/", RMALineStatusAPI.as_view()),  # POST line status update
    path("receipts/summary/", RMASummaryAPI.as_view()),          # GET dashboard cards
]
