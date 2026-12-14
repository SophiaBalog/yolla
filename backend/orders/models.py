from django.db import models

# Create your models here.
from django.db import models
from catalog.models import DailyMenu, DeliveryRun
from customers.models import Customer


class Order(models.Model):
    class SourceBot(models.TextChoices):
        TELEGRAM = "telegram", "Telegram"
        VIBER = "viber", "Viber"

    class DeliveryType(models.TextChoices):
        DELIVERY = "delivery", "Delivery"
        PICKUP = "pickup", "Pickup"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONFIRMED = "confirmed", "Confirmed"
        COOKING = "cooking", "Cooking"
        DELIVERING = "delivering", "Delivering"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    order_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        db_column="customer_id",
        related_name="orders",
    )
    daily_menu = models.ForeignKey(
        DailyMenu,
        on_delete=models.PROTECT,
        db_column="daily_menu_id",
        related_name="orders",
    )
    delivery_run = models.ForeignKey(
        DeliveryRun,
        on_delete=models.PROTECT,
        db_column="delivery_run_id",
        related_name="orders",
        null=True,
        blank=True,
    )
    source_bot = models.CharField(max_length=20, choices=SourceBot.choices)
    delivery_type = models.CharField(max_length=20, choices=DeliveryType.choices)
    delivery_address = models.CharField(max_length=255, null=True, blank=True)
    order_data = models.JSONField()
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    comment = models.TextField(null=True, blank=True)
    admin_note = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        db_table = "orders"

    def __str__(self):
        return f"Order #{self.order_id} ({self.status})"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        CARD_COURIER = "card_courier", "Card Courier"
        ONLINE = "online", "Online"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    payment_id = models.AutoField(primary_key=True)
    external_payment_id = models.CharField(
        max_length=128,
        unique=True,
        null=True,
        blank=True,
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        db_column="order_id",
        related_name="payments",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=20, choices=Method.choices)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "payments"

    def __str__(self):
        return f"Payment #{self.payment_id} — {self.amount} ({self.status})"


class BotUnrecognizedMessage(models.Model):
    class SourceBot(models.TextChoices):
        TELEGRAM = "telegram", "Telegram"
        VIBER = "viber", "Viber"

    class Status(models.TextChoices):
        NEW = "new", "New"
        IN_PROGRESS = "in_progress", "In Progress"
        CONVERTED_TO_ORDER = "converted_to_order", "Converted to Order"
        RESOLVED = "resolved", "Resolved"

    message_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        db_column="customer_id",
        related_name="unrecognized_messages",
        null=True,
        blank=True,
    )
    source_bot = models.CharField(max_length=20, choices=SourceBot.choices)
    sender_external_id = models.CharField(max_length=64)
    raw_text = models.TextField(null=True, blank=True)
    payload_json = models.JSONField(null=True, blank=True)
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.NEW,
    )
    resolved_order = models.ForeignKey(
        Order,
        on_delete=models.SET_NULL,
        db_column="resolved_order_id",
        related_name="resolved_from_messages",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "bot_unrecognized_messages"

    def __str__(self):
        return f"Msg #{self.message_id} [{self.source_bot}] ({self.status})"