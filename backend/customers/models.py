from django.db import models

# Create your models here.
from django.db import models


class Customer(models.Model):
    customer_id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=100, null=True, blank=True)
    phone_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    telegram_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    viber_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    default_address = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "customers"

    def __str__(self):
        return self.full_name or self.phone_number or f"Customer #{self.customer_id}"