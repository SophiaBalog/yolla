from rest_framework import serializers
from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            "customer_id",
            "full_name",
            "phone_number",
            "telegram_id",
            "viber_id",
            "default_address",
            "created_at",
        ]
        read_only_fields = ["customer_id", "created_at"]


class CustomerUpsertSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    phone_number = serializers.CharField(max_length=20, required=False, allow_blank=True, allow_null=True)
    telegram_id = serializers.CharField(max_length=64, required=False, allow_blank=True, allow_null=True)
    viber_id = serializers.CharField(max_length=64, required=False, allow_blank=True, allow_null=True)
    default_address = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)

    def validate(self, attrs):
        if not any([attrs.get("telegram_id"), attrs.get("viber_id"), attrs.get("phone_number")]):
            raise serializers.ValidationError(
                "Вкажіть хоча б один контакт/ідентифікатор: telegram_id, viber_id або phone_number."
            )
        return attrs


class CustomerUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            "full_name",
            "phone_number",
            "telegram_id",
            "viber_id",
            "default_address",
        ]