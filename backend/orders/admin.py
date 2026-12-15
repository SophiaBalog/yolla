from django.contrib import admin
from .models import BotUnrecognizedMessage, Order, Payment


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_id",
        "customer",
        "daily_menu",
        "delivery_run",
        "delivery_type",
        "total_amount",
        "status",
        "created_at",
    )
    list_filter = ("status", "delivery_type", "source_bot", "daily_menu__menu_date")
    search_fields = ("order_id", "customer__full_name", "customer__phone_number", "delivery_address")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("payment_id", "order", "amount", "method", "status", "external_payment_id", "paid_at")
    list_filter = ("status", "method")
    search_fields = ("external_payment_id", "order__order_id")


@admin.register(BotUnrecognizedMessage)
class BotUnrecognizedMessageAdmin(admin.ModelAdmin):
    list_display = ("message_id", "source_bot", "sender_external_id", "status", "resolved_order", "created_at")
    list_filter = ("status", "source_bot")
    search_fields = ("sender_external_id", "raw_text")