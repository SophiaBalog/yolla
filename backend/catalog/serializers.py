from rest_framework import serializers
from .models import DailyMenu, DeliveryRun, DeliveryZone


class DailyMenuSerializer(serializers.ModelSerializer):
    menu_date = serializers.DateField()

    class Meta:
        model = DailyMenu
        fields = [
            "daily_menu_id",
            "menu_date",
            "menu_data",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["daily_menu_id", "created_at"]

    def validate_menu_date(self, value):
        existing = DailyMenu.objects.filter(menu_date=value)
        if self.instance is not None:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("Меню на цю дату вже існує.")
        return value

    def validate_menu_data(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError(
                "menu_data має бути об'єктом (словником)."
            )

        for section in ("items", "combos"):
            if section not in value:
                continue

            group = value[section]
            if not isinstance(group, dict):
                raise serializers.ValidationError(
                    f"menu_data['{section}'] має бути об'єктом (словником)."
                )

            for entry_id, entry in group.items():
                if not isinstance(entry, dict):
                    raise serializers.ValidationError(
                        f"Позиція '{entry_id}' у menu_data['{section}'] має бути об'єктом."
                    )

                price = entry.get("price")
                if price is None:
                    continue
                if isinstance(price, bool) or not isinstance(price, (int, float)) or price < 0:
                    raise serializers.ValidationError(
                        f"Ціна позиції '{entry_id}' у menu_data['{section}'] "
                        "має бути невід'ємним числом."
                    )

                if section == "items" and "category" in entry:
                    category = entry.get("category")
                    if not isinstance(category, str) or not category.strip():
                        raise serializers.ValidationError(
                            f"Категорія страви '{entry_id}' у menu_data['items'] "
                            "має бути непорожнім рядком."
                        )

        return value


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