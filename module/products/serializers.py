from rest_framework import serializers
from module.products.models import ProductGroup, Brand, Unit, Product, ProductPriceHistory

class GroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductGroup
        fields = ["id", "name"]

class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name"]

class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = ["id", "name", "symbol"]

class ProductSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(source="group.name", read_only=True)
    brand_name = serializers.CharField(source="brand.name", read_only=True)
    uom_name   = serializers.CharField(source="uom.name", read_only=True)

    class Meta:
        model  = Product
        fields = [
            "id","group","group_name","brand","brand_name","name","sku","uom","uom_name",
            "purchase_rate","sale_rate","warranty_supported","warranty_days",
            "open_date","barcode","is_active","created_at","updated_at"
        ]

    def validate(self, data):
        ws = data.get("warranty_supported", getattr(self.instance, "warranty_supported", False))
        wd = data.get("warranty_days", getattr(self.instance, "warranty_days", 0))
        if ws and wd == 0:
            raise serializers.ValidationError({"warranty_days": "Warranty supported হলে days > 0 দিন।"})
        return data

class PriceHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model  = ProductPriceHistory
        fields = ["id","old_sale_rate","new_sale_rate",
                  "old_purchase_rate","new_purchase_rate","reason","changed_at"]

class PriceUpdateItemSerializer(serializers.Serializer):
    id            = serializers.IntegerField()
    sale_rate     = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    purchase_rate = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    reason        = serializers.CharField(required=False, allow_blank=True)

class BulkPriceUpdateSerializer(serializers.Serializer):
    items = PriceUpdateItemSerializer(many=True)
