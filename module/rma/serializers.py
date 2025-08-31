from rest_framework import serializers
from module.rma.models import RMARequest, RMARequestLine
from module.products.models import Product

# ---- Input line (allow product id or barcode)
class RMALineInSerializer(serializers.Serializer):
    product = serializers.IntegerField(required=False)
    barcode = serializers.CharField(required=False, allow_blank=True)
    serial_no = serializers.CharField(required=False, allow_blank=True)
    problem = serializers.CharField(required=False, allow_blank=True)

    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        if not data.get("product") and not data.get("barcode"):
            raise serializers.ValidationError({"product": "product বা barcode দিন"})
        if not data.get("product") and data.get("barcode"):
            prod = Product.objects.filter(barcode=data["barcode"]).first()
            if not prod:
                raise serializers.ValidationError({"barcode": "Invalid barcode"})
            data["product"] = prod.id
        return data

class RMACreateSerializer(serializers.Serializer):
    date = serializers.DateField()
    expected_delivery_date = serializers.DateField(required=False)
    customer = serializers.IntegerField(required=False)  # accounting.Account id
    client_name = serializers.CharField(required=False, allow_blank=True)
    client_mobile = serializers.CharField(required=False, allow_blank=True)
    client_address = serializers.CharField(required=False, allow_blank=True)
    company_name = serializers.CharField(required=False, allow_blank=True)
    company_mobile = serializers.CharField(required=False, allow_blank=True)
    company_address = serializers.CharField(required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)
    lines = RMALineInSerializer(many=True)

class RMALineOutSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    class Meta:
        model = RMARequestLine
        fields = ["id","product","product_name","barcode","serial_no","problem",
                  "status","resolution_note","service_fee","delivered_on","created_at"]

class RMADetailSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    lines = RMALineOutSerializer(many=True, read_only=True)
    class Meta:
        model = RMARequest
        fields = ["id","number","date","expected_delivery_date",
                  "customer","customer_name",
                  "client_name","client_mobile","client_address",
                  "company_name","company_mobile","company_address",
                  "note","lines","created_at"]

# ---- Status update
class LineStatusUpdateSerializer(serializers.Serializer):
    line_id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=[c[0] for c in RMARequestLine.STATUS_CHOICES])
    resolution_note = serializers.CharField(required=False, allow_blank=True)
    service_fee = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    delivered_on = serializers.DateField(required=False)
    # optional instant fee collection:
    cash_account = serializers.IntegerField(required=False)  # accounting.Account (is_cash_bank=True)
