from rest_framework import serializers
from .models import DailyMenu, DeliveryRun, DeliveryZone


class DailyMenuSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyMenu
        fields = [
            "daily_menu_id",
            "menu_date",
            "menu_data",
            "is_active",
            "created_at",
        ]


class DeliveryZoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryZone
        fields = [
            "zone_id",
            "name",
            "description",
            "is_active",
        ]


class DeliveryRunSerializer(serializers.ModelSerializer):
    zone_name = serializers.CharField(source="zone.name", read_only=True)
    courier_name = serializers.CharField(source="courier.full_name", read_only=True, default=None)
    active_orders_count = serializers.IntegerField(read_only=True, default=0)
    available_slots = serializers.SerializerMethodField()

    class Meta:
        model = DeliveryRun
        fields = [
            "run_id",
            "run_date",
            "run_no",
            "zone",
            "zone_name",
            "courier",
            "courier_name",
            "cutoff_at",
            "departs_at",
            "max_orders",
            "active_orders_count",
            "available_slots",
            "status",
        ]

    def get_available_slots(self, obj: DeliveryRun) -> int | None:
        if obj.max_orders is None:
            return None
        used = getattr(obj, "active_orders_count", 0)
        return max(obj.max_orders - used, 0)