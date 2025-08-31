from rest_framework import serializers
from module.sales.models import SaleVoucher, SaleLine, SaleReturnVoucher, SaleReturnLine
from module.products.models import Product

# ---- input lines (allow product id or barcode code)
class SaleLineInSerializer(serializers.Serializer):
    product = serializers.IntegerField(required=False)
    code    = serializers.CharField(required=False, allow_blank=True)
    qty       = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit_rate = serializers.DecimalField(max_digits=12, decimal_places=2)
    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        if not data.get("product") and not data.get("code"):
            raise serializers.ValidationError({"product": "product অথবা code (barcode) দিন"})
        if not data.get("product") and data.get("code"):
            prod = Product.objects.filter(barcode=data["code"]).first()
            if not prod:
                raise serializers.ValidationError({"code": "Invalid barcode"})
            data["product"] = prod.id
        return data

class SaleCreateSerializer(serializers.Serializer):
    date = serializers.DateField()
    customer = serializers.IntegerField()
    notes = serializers.CharField(required=False, allow_blank=True)
    lines = SaleLineInSerializer(many=True)
    discount_amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    cash_amount     = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    payment_mode_account = serializers.IntegerField(required=False)  # cash/bank ledger id

class SaleLineOutSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    class Meta:
        model = SaleLine
        fields = ["id","product","product_name","qty","unit_rate","amount"]

class SaleDetailSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    lines = SaleLineOutSerializer(many=True, read_only=True)
    class Meta:
        model = SaleVoucher
        fields = ["id","number","date","customer","customer_name","notes",
                  "total_amount","discount_amount","cash_amount","due_amount",
                  "status","lines","created_at"]

# ---- returns
class SaleReturnLineInSerializer(serializers.Serializer):
    product = serializers.IntegerField(required=False)
    code    = serializers.CharField(required=False, allow_blank=True)
    qty       = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit_rate = serializers.DecimalField(max_digits=12, decimal_places=2)
    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        if not data.get("product") and not data.get("code"):
            raise serializers.ValidationError({"product":"product বা code দিন"})
        if not data.get("product") and data.get("code"):
            prod = Product.objects.filter(barcode=data["code"]).first()
            if not prod:
                raise serializers.ValidationError({"code":"Invalid barcode"})
            data["product"] = prod.id
        return data

class SaleReturnCreateSerializer(serializers.Serializer):
    date = serializers.DateField()
    customer = serializers.IntegerField()
    notes = serializers.CharField(required=False, allow_blank=True)
    lines = SaleReturnLineInSerializer(many=True)

class SaleReturnLineOutSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    class Meta:
        model = SaleReturnLine
        fields = ["id","product","product_name","qty","unit_rate","amount"]

class SaleReturnDetailSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    lines = SaleReturnLineOutSerializer(many=True, read_only=True)
    class Meta:
        model = SaleReturnVoucher
        fields = ["id","number","date","customer","customer_name","notes",
                  "total_amount","status","lines","created_at"]
