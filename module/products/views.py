from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from django.utils import timezone

from module.products.models import ProductGroup, Brand, Unit, Product, ProductPriceHistory
from module.products.serializers import (
    GroupSerializer, BrandSerializer, UnitSerializer,
    ProductSerializer, PriceHistorySerializer,
    BulkPriceUpdateSerializer
)

def api_response(success=True, message="", data=None, status_code=200, **meta):
    body = {
        "success": success,
        "message": message,
        "data": data,
        "timestamp": timezone.now().isoformat()
    }
    if meta: body["meta"] = meta
    return Response(body, status=status_code)

class DefaultPaginator(PageNumberPagination):
    page_size = 15
    page_size_query_param = "page_size"
    max_page_size = 200

# ---- GROUP ----
class GroupListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        search = request.GET.get("search", "")
        qs = ProductGroup.objects.all()
        if search: qs = qs.filter(name__icontains=search)

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs, request, view=self)
        ser = GroupSerializer(page, many=True)
        return pg.get_paginated_response({"success": True, "message": "Group list", "data": ser.data})

    def post(self, request):
        ser = GroupSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        try:
            obj = ser.save()
        except IntegrityError:
            return api_response(False, "Group already exists.", 409)
        return api_response(True, "Group created", GroupSerializer(obj).data, 201)

class GroupDetailAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, pk): return ProductGroup.objects.filter(pk=pk).first()

    def get(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Group not found", 404)
        return api_response(True, "Group detail", GroupSerializer(obj).data)

    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Group not found", 404)
        ser = GroupSerializer(obj, data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        try:
            ser.save()
        except IntegrityError:
            return api_response(False, "Duplicate group name.", 409)
        return api_response(True, "Group updated", ser.data)

    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Group not found", 404)
        obj.delete(); return api_response(True, "Group deleted")

# ---- BRAND ----
class BrandListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        search = request.GET.get("search", "")
        qs = Brand.objects.all()
        if search: qs = qs.filter(name__icontains=search)

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs, request, view=self)
        ser = BrandSerializer(page, many=True)
        return pg.get_paginated_response({"success": True, "message": "Brand list", "data": ser.data})

    def post(self, request):
        ser = BrandSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        try:
            obj = ser.save()
        except IntegrityError:
            return api_response(False, "Brand already exists.", 409)
        return api_response(True, "Brand created", BrandSerializer(obj).data, 201)

class BrandDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get_object(self, pk): return Brand.objects.filter(pk=pk).first()

    def get(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Brand not found", 404)
        return api_response(True, "Brand detail", BrandSerializer(obj).data)

    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Brand not found", 404)
        ser = BrandSerializer(obj, data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        try:
            ser.save()
        except IntegrityError:
            return api_response(False, "Duplicate brand name.", 409)
        return api_response(True, "Brand updated", ser.data)

    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Brand not found", 404)
        obj.delete(); return api_response(True, "Brand deleted")

# ---- UNIT ----
class UnitListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        search = request.GET.get("search", "")
        qs = Unit.objects.all()
        if search: qs = qs.filter(Q(name__icontains=search) | Q(symbol__icontains=search))

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs, request, view=self)
        ser = UnitSerializer(page, many=True)
        return pg.get_paginated_response({"success": True, "message": "Unit list", "data": ser.data})

    def post(self, request):
        ser = UnitSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        try:
            obj = ser.save()
        except IntegrityError:
            return api_response(False, "Unit already exists.", 409)
        return api_response(True, "Unit created", UnitSerializer(obj).data, 201)

class UnitDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get_object(self, pk): return Unit.objects.filter(pk=pk).first()

    def get(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Unit not found", 404)
        return api_response(True, "Unit detail", UnitSerializer(obj).data)

    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Unit not found", 404)
        ser = UnitSerializer(obj, data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        try:
            ser.save()
        except IntegrityError:
            return api_response(False, "Duplicate unit.", 409)
        return api_response(True, "Unit updated", ser.data)

    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Unit not found", 404)
        obj.delete(); return api_response(True, "Unit deleted")

# ---- PRODUCT (items) ----
class ProductListCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Product.objects.select_related("group","brand","uom").all()

        if gid := request.GET.get("group"): qs = qs.filter(group_id=gid)
        if bid := request.GET.get("brand"): qs = qs.filter(brand_id=bid)
        if uid := request.GET.get("uom"):   qs = qs.filter(uom_id=uid)
        if "is_active" in request.GET:
            qs = qs.filter(is_active=request.GET.get("is_active") in ["1","true","True"])
        if s := request.GET.get("search"):
            qs = qs.filter(Q(name__icontains=s) | Q(sku__icontains=s) | Q(barcode__icontains=s))

        pg = DefaultPaginator(); page = pg.paginate_queryset(qs.order_by("name"), request, view=self)
        ser = ProductSerializer(page, many=True)
        return pg.get_paginated_response({"success": True, "message": "Product list", "data": ser.data})

    def post(self, request):
        ser = ProductSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        try:
            obj = ser.save()
        except IntegrityError:
            return api_response(False, "Duplicate SKU or Barcode.", 409)
        return api_response(True, "Product created", ProductSerializer(obj).data, 201)

class ProductDetailAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get_object(self, pk): return Product.objects.filter(pk=pk).first()

    def get(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Product not found", 404)
        return api_response(True, "Product detail", ProductSerializer(obj).data)

    def put(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Product not found", 404)
        ser = ProductSerializer(obj, data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        try:
            ser.save()
        except IntegrityError:
            return api_response(False, "Duplicate SKU or Barcode.", 409)
        return api_response(True, "Product updated", ser.data)

    def delete(self, request, pk):
        obj = self.get_object(pk)
        if not obj: return api_response(False, "Product not found", 404)
        obj.delete(); return api_response(True, "Product deleted")

class ProductPriceHistoryAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, pk):
        if not Product.objects.filter(pk=pk).exists():
            return api_response(False, "Product not found", 404)
        qs = ProductPriceHistory.objects.filter(product_id=pk)
        return api_response(True, "Price history", PriceHistorySerializer(qs, many=True).data)

class ProductBulkPriceUpdateAPI(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        ser = BulkPriceUpdateSerializer(data=request.data)
        if not ser.is_valid():
            return api_response(False, "Validation error", ser.errors, 400)
        items = ser.validated_data["items"]; updated = []
        with transaction.atomic():
            for it in items:
                try:
                    p = Product.objects.select_for_update().get(id=it["id"])
                except Product.DoesNotExist:
                    continue
                old_sr, old_pr = p.sale_rate, p.purchase_rate
                new_sr = it.get("sale_rate", p.sale_rate)
                new_pr = it.get("purchase_rate", p.purchase_rate)
                if (new_sr != old_sr) or (new_pr != old_pr):
                    p.sale_rate, p.purchase_rate = new_sr, new_pr
                    p.save(update_fields=["sale_rate","purchase_rate","updated_at"])
                    ProductPriceHistory.objects.create(
                        product=p,
                        old_sale_rate=old_sr, new_sale_rate=new_sr,
                        old_purchase_rate=old_pr, new_purchase_rate=new_pr,
                        reason=it.get("reason",""),
                    )
                    updated.append(p.id)
        return api_response(True, "Prices updated", {"updated_ids": updated})

class ProductBarcodeAPI(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, code):
        obj = Product.objects.filter(barcode=code).first()
        if not obj: return api_response(False, "Product not found for this barcode", 404)
        return api_response(True, "Product by barcode", ProductSerializer(obj).data)
