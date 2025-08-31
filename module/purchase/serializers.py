from rest_framework import serializers
from module.purchase.models import PurchaseVoucher, PurchaseLine, PurchaseReturnVoucher, PurchaseReturnLine
from module.products.models import Product
from module.accounting.models import Account

class PurchaseLineInSerializer(serializers.Serializer):
    # either product OR code (barcode) দিতে পারো
    product = serializers.IntegerField(required=False)
    code    = serializers.CharField(required=False, allow_blank=True)
    qty     = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit_rate = serializers.DecimalField(max_digits=12, decimal_places=2)

    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        pid = data.get("product")
        code = data.get("code")
        if not pid and not code:
            raise serializers.ValidationError({"product": "product অথবা code (barcode) দিন"})
        if not pid and code:
            prod = Product.objects.filter(barcode=code).first()
            if not prod:
                raise serializers.ValidationError({"code": "Invalid barcode"})
            data["product"] = prod.id
        return data

class PurchaseCreateSerializer(serializers.Serializer):
    date = serializers.DateField()
    supplier = serializers.IntegerField()
    notes = serializers.CharField(required=False, allow_blank=True)
    lines = PurchaseLineInSerializer(many=True)

    # optional payment at purchase time
    paid_amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    payment_mode_account = serializers.IntegerField(required=False)  # cash/bank ledger id

class PurchaseDetailLineSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    class Meta:
        model = PurchaseLine
        fields = ["id","product","product_name","qty","unit_rate","amount"]

class PurchaseDetailSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    lines = PurchaseDetailLineSerializer(many=True, read_only=True)
    class Meta:
        model = PurchaseVoucher
        fields = ["id","number","date","supplier","supplier_name","notes",
                  "total_amount","paid_amount","due_amount","status","lines","created_at"]

class PurchaseReturnLineInSerializer(serializers.Serializer):
    product = serializers.IntegerField(required=False)
    code    = serializers.CharField(required=False, allow_blank=True)
    qty     = serializers.DecimalField(max_digits=12, decimal_places=2)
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

class PurchaseReturnCreateSerializer(serializers.Serializer):
    date = serializers.DateField()
    supplier = serializers.IntegerField()
    notes = serializers.CharField(required=False, allow_blank=True)
    lines = PurchaseReturnLineInSerializer(many=True)

class PurchaseReturnDetailLineSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    class Meta:
        model = PurchaseReturnLine
        fields = ["id","product","product_name","qty","unit_rate","amount"]

class PurchaseReturnDetailSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    lines = PurchaseReturnDetailLineSerializer(many=True, read_only=True)
    class Meta:
        model = PurchaseReturnVoucher
        fields = ["id","number","date","supplier","supplier_name","notes",
                  "total_amount","status","lines","created_at"]
