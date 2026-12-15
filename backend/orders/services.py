from decimal import Decimal
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from catalog.models import DailyMenu, DeliveryRun
from customers.models import Customer
from .models import Order, Payment


class OrderValidationError(Exception):
    """Помилка бізнес-правил оформлення або оновлення замовлення."""


def get_or_create_customer_from_payload(data: dict) -> Customer:
    lookup = Q()
    if data.get("telegram_id"):
        lookup |= Q(telegram_id=data["telegram_id"])
    if data.get("viber_id"):
        lookup |= Q(viber_id=data["viber_id"])
    if data.get("phone_number"):
        lookup |= Q(phone_number=data["phone_number"])

    customer = Customer.objects.filter(lookup).first()
    if not customer:
        return Customer.objects.create(
            full_name=data.get("full_name"),
            phone_number=data.get("phone_number"),
            telegram_id=data.get("telegram_id"),
            viber_id=data.get("viber_id"),
            default_address=data.get("delivery_address"),
        )

    updated_fields = []
    if data.get("full_name") and not customer.full_name:
        customer.full_name = data["full_name"]
        updated_fields.append("full_name")
    if data.get("phone_number") and not customer.phone_number:
        customer.phone_number = data["phone_number"]
        updated_fields.append("phone_number")
    if data.get("telegram_id") and not customer.telegram_id:
        customer.telegram_id = data["telegram_id"]
        updated_fields.append("telegram_id")
    if data.get("viber_id") and not customer.viber_id:
        customer.viber_id = data["viber_id"]
        updated_fields.append("viber_id")
    if data.get("delivery_address") and not customer.default_address:
        customer.default_address = data["delivery_address"]
        updated_fields.append("default_address")

    if updated_fields:
        customer.save(update_fields=updated_fields)

    return customer


def calculate_order_total(menu_data: dict, order_data: dict) -> Decimal:
    """
    Перераховує total_amount за серверним menu_data.
    Очікує в menu_data словники 'items' та 'combos' з ціною 'price',
    а в order_data — списки 'items' та 'combos' з {'id': ..., 'qty': ...}.
    """
    total = Decimal("0.00")
    menu_items = menu_data.get("items", {})
    menu_combos = menu_data.get("combos", {})

    for item in order_data.get("items", []):
        item_id = str(item.get("id"))
        entry = menu_items.get(item_id)
        if not entry or "price" not in entry:
            raise OrderValidationError(f"Позицію '{item_id}' не знайдено в денному меню.")
        qty = int(item.get("qty", 0))
        if qty <= 0:
            raise OrderValidationError("Кількість позиції має бути більшою за 0.")
        total += Decimal(str(entry["price"])) * qty

    for combo in order_data.get("combos", []):
        combo_id = str(combo.get("id"))
        entry = menu_combos.get(combo_id)
        if not entry or "price" not in entry:
            raise OrderValidationError(f"Комбо '{combo_id}' не знайдено в денному меню.")
        qty = int(combo.get("qty", 0))
        if qty <= 0:
            raise OrderValidationError("Кількість комбо має бути більшою за 0.")
        total += Decimal(str(entry["price"])) * qty

    return total.quantize(Decimal("0.01"))


def validate_and_lock_run(delivery_run_id: int | None, delivery_type: str) -> DeliveryRun | None:
    if delivery_type == Order.DeliveryType.PICKUP:
        return None

    if not delivery_run_id:
        raise OrderValidationError("Для доставки потрібно вказати рейс (delivery_run_id).")

    run = DeliveryRun.objects.select_for_update().filter(pk=delivery_run_id).first()
    if not run:
        raise OrderValidationError("Рейс доставки не знайдено.")

    if run.status != DeliveryRun.Status.OPEN:
        raise OrderValidationError("Прийом замовлень на цей рейс уже закрито.")

    if timezone.now() > run.cutoff_at:
        raise OrderValidationError("Минув час прийому замовлень (cutoff_at) для цього рейсу.")

    if run.max_orders is not None:
        active_count = run.orders.exclude(status=Order.Status.CANCELLED).count()
        if active_count >= run.max_orders:
            raise OrderValidationError("Досягнуто ліміт замовлень на цей рейс.")

    return run


@transaction.atomic
def create_order_with_payment(
    *,
    customer: Customer,
    daily_menu: DailyMenu,
    source_bot: str,
    delivery_type: str,
    delivery_address: str | None,
    delivery_run_id: int | None,
    order_data: dict,
    payment_method: str,
    external_payment_id: str | None = None,
    comment: str | None = None,
) -> tuple[Order, Payment]:
    if not daily_menu.is_active:
        raise OrderValidationError("Обране денне меню неактивне.")

    if delivery_type == Order.DeliveryType.DELIVERY and not delivery_address:
        raise OrderValidationError("Для доставки необхідно вказати адресу.")

    run = validate_and_lock_run(delivery_run_id=delivery_run_id, delivery_type=delivery_type)
    total_amount = calculate_order_total(menu_data=daily_menu.menu_data, order_data=order_data)

    if external_payment_id:
        existing_payment = (
            Payment.objects.select_related("order")
            .filter(external_payment_id=external_payment_id)
            .first()
        )
        if existing_payment:
            return existing_payment.order, existing_payment

    order = Order.objects.create(
        customer=customer,
        daily_menu=daily_menu,
        delivery_run=run,
        source_bot=source_bot,
        delivery_type=delivery_type,
        delivery_address=delivery_address if delivery_type == Order.DeliveryType.DELIVERY else None,
        order_data=order_data,
        total_amount=total_amount,
        comment=comment,
        status=Order.Status.NEW,
    )

    payment = Payment.objects.create(
        external_payment_id=external_payment_id,
        order=order,
        amount=total_amount,
        method=payment_method,
        status=Payment.Status.PENDING,
    )

    return order, payment