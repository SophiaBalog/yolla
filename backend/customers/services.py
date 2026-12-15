from django.db.models import Q, QuerySet
from .models import Customer


def get_customers_queryset(
    *,
    search: str | None = None,
    telegram_id: str | None = None,
    viber_id: str | None = None,
    phone_number: str | None = None,
) -> QuerySet[Customer]:
    queryset = Customer.objects.all().order_by("-created_at", "-customer_id")

    if telegram_id:
        queryset = queryset.filter(telegram_id=telegram_id)
    if viber_id:
        queryset = queryset.filter(viber_id=viber_id)
    if phone_number:
        queryset = queryset.filter(phone_number=phone_number)

    if search:
        term = search.strip()
        queryset = queryset.filter(
            Q(full_name__icontains=term)
            | Q(phone_number__icontains=term)
            | Q(telegram_id__icontains=term)
            | Q(viber_id__icontains=term)
            | Q(default_address__icontains=term)
        )

    return queryset


def find_or_create_customer(data: dict) -> tuple[Customer, bool]:
    """
    Шукає клієнта за telegram_id, viber_id або phone_number.
    Якщо знаходить — доповнює порожні поля; якщо ні — створює новий запис.
    Повертає (customer, created).
    """
    lookup = Q()
    if data.get("telegram_id"):
        lookup |= Q(telegram_id=data["telegram_id"])
    if data.get("viber_id"):
        lookup |= Q(viber_id=data["viber_id"])
    if data.get("phone_number"):
        lookup |= Q(phone_number=data["phone_number"])

    customer = Customer.objects.filter(lookup).first() if lookup else None
    if not customer:
        created_customer = Customer.objects.create(
            full_name=data.get("full_name"),
            phone_number=data.get("phone_number"),
            telegram_id=data.get("telegram_id"),
            viber_id=data.get("viber_id"),
            default_address=data.get("default_address"),
        )
        return created_customer, True

    updated_fields = []
    for field in ("full_name", "phone_number", "telegram_id", "viber_id", "default_address"):
        new_value = data.get(field)
        if new_value and not getattr(customer, field):
            setattr(customer, field, new_value)
            updated_fields.append(field)

    if updated_fields:
        customer.save(update_fields=updated_fields)

    return customer, False