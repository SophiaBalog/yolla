from rest_framework import serializers
from .models import BotUnrecognizedMessage, Order, Payment


class BlankToNoneMixin:
    blank_to_none_fields: tuple[str, ...] = ()

    def to_internal_value(self, data):
        mutable = data.copy() if hasattr(data, "copy") else dict(data)
        for field_name in self.blank_to_none_fields:
            if field_name in mutable and isinstance(mutable[field_name], str):
                if mutable[field_name].strip() == "":
                    mutable[field_name] = None
        return super().to_internal_value(mutable)


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "payment_id",
            "external_payment_id",
            "amount",
            "method",
            "status",
            "paid_at",
        ]


class OrderSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone_number", read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "order_id",
            "customer",
            "customer_name",
            "customer_phone",
            "daily_menu",
            "delivery_run",
            "source_bot",
            "delivery_type",
            "delivery_address",
            "order_data",
            "total_amount",
            "comment",
            "admin_note",
            "status",
            "created_at",
            "updated_at",
            "payments",
        ]
        read_only_fields = ["order_id", "total_amount", "created_at", "updated_at"]


class OrderCreateSerializer(BlankToNoneMixin, serializers.Serializer):
    blank_to_none_fields = (
        "telegram_id",
        "viber_id",
        "phone_number",
        "full_name",
        "delivery_address",
        "comment",
        "external_payment_id",
    )

    source_bot = serializers.ChoiceField(choices=Order.SourceBot.choices)
    telegram_id = serializers.CharField(max_length=64, required=False, allow_blank=True, allow_null=True)
    viber_id = serializers.CharField(max_length=64, required=False, allow_blank=True, allow_null=True)
    phone_number = serializers.CharField(max_length=20, required=False, allow_blank=True, allow_null=True)
    full_name = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)

    daily_menu_id = serializers.IntegerField(required=False, allow_null=True)
    delivery_run_id = serializers.IntegerField(required=False, allow_null=True)
    delivery_type = serializers.ChoiceField(choices=Order.DeliveryType.choices)
    delivery_address = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)
    order_data = serializers.JSONField()
    comment = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    payment_method = serializers.ChoiceField(choices=Payment.Method.choices)
    external_payment_id = serializers.CharField(max_length=128, required=False, allow_blank=True, allow_null=True)

    def validate(self, attrs):
        if not any([attrs.get("telegram_id"), attrs.get("viber_id"), attrs.get("phone_number")]):
            raise serializers.ValidationError(
                "Вкажіть хоча б один ідентифікатор клієнта: telegram_id, viber_id або phone_number."
            )
        return attrs


class OrderUpdateSerializer(BlankToNoneMixin, serializers.ModelSerializer):
    blank_to_none_fields = ("delivery_address", "admin_note")

    class Meta:
        model = Order
        fields = [
            "status",
            "admin_note",
            "delivery_run",
            "delivery_address",
            "order_data",
        ]


class CourierRunOrderSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="customer.full_name", read_only=True)
    phone_number = serializers.CharField(source="customer.phone_number", read_only=True)
    payment = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "order_id",
            "status",
            "delivery_address",
            "full_name",
            "phone_number",
            "order_data",
            "comment",
            "total_amount",
            "payment",
        ]

    def get_payment(self, obj: Order) -> dict | None:
        payments = list(obj.payments.all())
        if not payments:
            return None
        latest_payment = max(payments, key=lambda p: p.payment_id)
        return {
            "method": latest_payment.method,
            "status": latest_payment.status,
            "amount": str(latest_payment.amount),
        }


class UnrecognizedMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = BotUnrecognizedMessage
        fields = [
            "message_id",
            "customer",
            "source_bot",
            "sender_external_id",
            "raw_text",
            "payload_json",
            "status",
            "resolved_order",
            "created_at",
            "resolved_at",
        ]
        read_only_fields = ["message_id", "created_at", "resolved_at"]

    def validate(self, attrs):
        status_val = attrs.get("status", getattr(self.instance, "status", BotUnrecognizedMessage.Status.NEW))
        resolved_order = attrs.get("resolved_order", getattr(self.instance, "resolved_order", None))
        if status_val == BotUnrecognizedMessage.Status.CONVERTED_TO_ORDER and not resolved_order:
            raise serializers.ValidationError(
                {"resolved_order": "Для статусу 'converted_to_order' необхідно вказати resolved_order."}
            )
        return attrs

    