from django.db import models

# Create your models here.
from django.db import models


class Courier(models.Model):
    courier_id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20, unique=True)
    telegram_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "couriers"

    def __str__(self):
        return f"{self.full_name} ({self.phone_number})"


class DeliveryZone(models.Model):
    zone_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "delivery_zones"

    def __str__(self):
        return self.name


class DeliveryRun(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"
        DISPATCHED = "dispatched", "Dispatched"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    run_id = models.AutoField(primary_key=True)
    run_date = models.DateField()
    run_no = models.PositiveSmallIntegerField(default=1)
    courier = models.ForeignKey(
        Courier,
        on_delete=models.PROTECT,
        db_column="courier_id",
        related_name="delivery_runs",
        null=True,
        blank=True,
    )
    zone = models.ForeignKey(
        DeliveryZone,
        on_delete=models.PROTECT,
        db_column="zone_id",
        related_name="delivery_runs",
    )
    cutoff_at = models.DateTimeField()
    departs_at = models.DateTimeField(null=True, blank=True)
    max_orders = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )

    class Meta:
        db_table = "delivery_runs"
        constraints = [
            models.UniqueConstraint(
                fields=["zone", "run_date", "run_no"],
                name="uq_zone_date_run",
            )
        ]

    def __str__(self):
        return f"Run #{self.run_id} — {self.zone} ({self.run_date}, №{self.run_no})"


class DailyMenu(models.Model):
    daily_menu_id = models.AutoField(primary_key=True)
    menu_date = models.DateField(unique=True)
    menu_data = models.JSONField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "daily_menus"

    def __str__(self):
        return f"Menu {self.menu_date}"