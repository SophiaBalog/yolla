from decimal import Decimal, DecimalException
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from catalog.models import DailyMenu, DeliveryRun
from customers.models import Customer
from .models import Order, Payment

MAX_QTY_PER_LINE = 50


class OrderValidationError(Exception):
    """Помилка бізнес-правил оформлення або оновлення замовлення."""


def _normalize_optional_str(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _parse_qty(raw_qty, label: str) -> int:
    if isinstance(raw_qty, bool) or not isinstance(raw_qty, (int, str)):
        raise OrderValidationError(f"Некоректна кількість для {label}.")
    try:
        qty = int(raw_qty)
    except ValueError as exc:
        raise OrderValidationError(f"Некоректна кількість для {label}.") from exc
    if not (1 <= qty <= MAX_QTY_PER_LINE):
        raise OrderValidationError(
            f"Кількість для {label} має бути в межах від 1 до {MAX_QTY_PER_LINE}."
        )
    return qty


def _parse_price(raw_price, label: str) -> Decimal:
    if isinstance(raw_price, bool):
        raise OrderValidationError(f"Некоректна ціна для {label}.")
    try:
        price = Decimal(str(raw_price))
    except (TypeError, ValueError, DecimalException) as exc:
        raise OrderValidationError(f"Некоректна ціна для {label}.") from exc
    if not price.is_finite() or price < Decimal("0.00"):
        raise OrderValidationError(f"Некоректна ціна для {label}.")
    return price


def get_or_create_customer_from_payload(data: dict) -> Customer:
    telegram_id = _normalize_optional_str(data.get("telegram_id"))
    viber_id = _normalize_optional_str(data.get("viber_id"))
    phone_number = _normalize_optional_str(data.get("phone_number"))
    full_name = _normalize_optional_str(data.get("full_name"))
    default_address = _normalize_optional_str(data.get("delivery_address"))

    lookup = Q()
    if telegram_id:
        lookup |= Q(telegram_id=telegram_id)
    if viber_id:
        lookup |= Q(viber_id=viber_id)
    if phone_number:
        lookup |= Q(phone_number=phone_number)

    if not lookup:
        raise OrderValidationError(
            "Вкажіть хоча б один ідентифікатор клієнта: telegram_id, viber_id або phone_number."
        )

    customer = Customer.objects.filter(lookup).order_by("customer_id").first()
    if not customer:
        return Customer.objects.create(
            full_name=full_name,
            phone_number=phone_number,
            telegram_id=telegram_id,
            viber_id=viber_id,
            default_address=default_address,
        )

    updated_fields = []
    if full_name and not customer.full_name:
        customer.full_name = full_name
        updated_fields.append("full_name")
    if phone_number and not customer.phone_number:
        customer.phone_number = phone_number
        updated_fields.append("phone_number")
    if telegram_id and not customer.telegram_id:
        customer.telegram_id = telegram_id
        updated_fields.append("telegram_id")
    if viber_id and not customer.viber_id:
        customer.viber_id = viber_id
        updated_fields.append("viber_id")
    if default_address and not customer.default_address:
        customer.default_address = default_address
        updated_fields.append("default_address")

    if updated_fields:
        customer.save(update_fields=updated_fields)

    return customer


def _get_menu_catalog(menu_data: dict, section: str) -> dict:
    catalog = menu_data.get(section)
    if catalog is None:
        return {}
    if not isinstance(catalog, dict):
        raise OrderValidationError(f"Некоректна структура menu_data['{section}'].")
    return catalog


def _parse_order_lines(order_data: dict, section: str, label_prefix: str) -> list[dict]:
    entries = order_data.get(section)
    if entries is None:
        return []
    if not isinstance(entries, list):
        raise OrderValidationError(f"Некоректна структура order_data['{section}'].")

    parsed: list[dict] = []
    for line in entries:
        if not isinstance(line, dict) or line.get("id") is None:
            raise OrderValidationError(f"Некоректний рядок {label_prefix} в order_data.")
        entry_id = _normalize_optional_str(str(line["id"]))
        if not entry_id:
            raise OrderValidationError(f"Порожній id {label_prefix} в order_data.")
        qty = _parse_qty(line.get("qty"), f"{label_prefix} '{entry_id}'")
        parsed.append({"id": entry_id, "qty": qty, "items": line.get("items")})
    return parsed


def _iter_combo_components(raw_items):
    if raw_items is None:
        return
    if isinstance(raw_items, dict):
        for key, value in raw_items.items():
            if isinstance(value, list):
                for entry in value:
                    if isinstance(entry, dict):
                        yield entry.get("id", entry.get("item_id")), entry.get("qty", 1)
                    else:
                        yield entry, 1
            elif isinstance(value, dict):
                if "id" in value or "item_id" in value:
                    yield value.get("id", value.get("item_id")), value.get("qty", 1)
                else:
                    for sub_key, sub_value in value.items():
                        if isinstance(sub_value, dict):
                            yield sub_value.get("id", sub_key), sub_value.get("qty", 1)
                        else:
                            yield sub_key, (
                                sub_value
                                if isinstance(sub_value, int) and not isinstance(sub_value, bool)
                                else 1
                            )
            else:
                yield key, value if isinstance(value, int) and not isinstance(value, bool) else 1
        return
    if isinstance(raw_items, list):
        for entry in raw_items:
            if isinstance(entry, dict):
                yield entry.get("id", entry.get("item_id")), entry.get("qty", 1)
            else:
                yield entry, 1


def _json_price(price: Decimal) -> float:
    return float(price.quantize(Decimal("0.01")))


def _build_order_snapshot(menu_data: dict, order_data: dict) -> tuple[dict, Decimal]:
    """
    Валідує вибір позицій за серверним menu_data, будує снапшот order_data
    та рахує total_amount.
    - items (окремі страви) — за ціною кожної позиції з menu_data;
    - combos — за фіксованою ціною набору з menu_data. Страви, які користувач
      обрав у комбо, зберігаються у снапшоті, але не додаються до суми.
    """
    if not isinstance(menu_data, dict) or not isinstance(order_data, dict):
        raise OrderValidationError("Некоректний формат даних меню або замовлення.")

    items_catalog = _get_menu_catalog(menu_data, "items")
    combos_catalog = _get_menu_catalog(menu_data, "combos")

    snapshot: dict = {"items": [], "combos": []}
    total = Decimal("0.00")
    lines_count = 0

    for line in _parse_order_lines(order_data, "items", "позиції"):
        entry_id, qty = line["id"], line["qty"]
        menu_entry = items_catalog.get(entry_id)
        if not isinstance(menu_entry, dict) or "price" not in menu_entry:
            raise OrderValidationError(f"'{entry_id}' не знайдено в денному меню.")

        price = _parse_price(menu_entry["price"], f"позиції '{entry_id}'")
        total += price * qty
        lines_count += 1
        snapshot["items"].append(
            {
                "id": entry_id,
                "name": str(menu_entry.get("name") or entry_id),
                "category": str(menu_entry.get("category") or "other"),
                "price": _json_price(price),
                "qty": qty,
            }
        )

    for line in _parse_order_lines(order_data, "combos", "комбо"):
        entry_id, qty = line["id"], line["qty"]
        menu_entry = combos_catalog.get(entry_id)
        if not isinstance(menu_entry, dict) or "price" not in menu_entry:
            raise OrderValidationError(f"'{entry_id}' не знайдено в денному меню.")

        price = _parse_price(menu_entry["price"], f"комбо '{entry_id}'")
        total += price * qty
        lines_count += 1

        components = []
        for component_id, component_qty in _iter_combo_components(line.get("items")):
            comp_id = (
                _normalize_optional_str(str(component_id))
                if component_id is not None
                else None
            )
            if not comp_id:
                continue
            item_meta = items_catalog.get(comp_id)
            if not isinstance(item_meta, dict):
                raise OrderValidationError(
                    f"Страву '{comp_id}' зі складу комбо '{entry_id}' не знайдено в денному меню."
                )
            comp_price = _parse_price(item_meta.get("price", 0), f"страви '{comp_id}'")
            comp_qty = _parse_qty(
                component_qty, f"страви '{comp_id}' у складі комбо '{entry_id}'"
            )
            components.append(
                {
                    "id": comp_id,
                    "name": str(item_meta.get("name") or comp_id),
                    "category": str(item_meta.get("category") or "other"),
                    "price": _json_price(comp_price),
                    "qty": comp_qty,
                }
            )

        snapshot["combos"].append(
            {
                "id": entry_id,
                "name": str(menu_entry.get("name") or entry_id),
                "price": _json_price(price),
                "qty": qty,
                "items": components,
            }
        )

    if lines_count == 0:
        raise OrderValidationError("Замовлення не може бути порожнім.")

    return snapshot, total.quantize(Decimal("0.01"))


def build_order_data_snapshot(menu_data: dict, order_data: dict) -> dict:
    snapshot, _ = _build_order_snapshot(menu_data, order_data)
    return snapshot


def calculate_order_total(menu_data: dict, order_data: dict) -> Decimal:
    """
    Розраховує total_amount за серверним menu_data.
    Очікує в order_data списки 'items' та 'combos' з {'id': ..., 'qty': ...}.
    """
    _, total = _build_order_snapshot(menu_data, order_data)
    return total


def validate_and_lock_run(
    delivery_run_id: int | None,
    delivery_type: str,
    daily_menu: DailyMenu,
) -> DeliveryRun | None:
    if delivery_type == Order.DeliveryType.PICKUP:
        return None

    if not delivery_run_id:
        raise OrderValidationError("Для доставки потрібно вказати рейс (delivery_run_id).")

    run = DeliveryRun.objects.select_for_update().filter(pk=delivery_run_id).first()
    if not run:
        raise OrderValidationError("Рейс доставки не знайдено.")

    if run.run_date != daily_menu.menu_date:
        raise OrderValidationError("Дата рейсу не збігається з датою обраного меню.")

    if run.status != DeliveryRun.Status.OPEN:
        raise OrderValidationError("Прийом замовлень на цей рейс уже закрито.")

    if timezone.now() > run.cutoff_at:
        raise OrderValidationError("Минув час прийому замовлень (cutoff_at) для цього рейсу.")

    if run.max_orders is not None:
        active_count = run.orders.exclude(status=Order.Status.CANCELLED).count()
        if active_count >= run.max_orders:
            raise OrderValidationError("Досягнуто ліміт замовлень на цей рейс.")

    return run


def _find_existing_payment(external_payment_id: str | None) -> Payment | None:
    if not external_payment_id:
        return None
    return (
        Payment.objects.select_related("order")
        .filter(external_payment_id=external_payment_id)
        .first()
    )


@transaction.atomic
def _create_order_with_payment_tx(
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

    normalized_address = _normalize_optional_str(delivery_address)
    if delivery_type == Order.DeliveryType.DELIVERY and not normalized_address:
        raise OrderValidationError("Для доставки необхідно вказати адресу.")

    run = validate_and_lock_run(
        delivery_run_id=delivery_run_id,
        delivery_type=delivery_type,
        daily_menu=daily_menu,
    )
    order_snapshot, total_amount = _build_order_snapshot(
        daily_menu.menu_data, order_data
    )

    order = Order.objects.create(
        customer=customer,
        daily_menu=daily_menu,
        delivery_run=run,
        source_bot=source_bot,
        delivery_type=delivery_type,
        delivery_address=normalized_address if delivery_type == Order.DeliveryType.DELIVERY else None,
        order_data=order_snapshot,
        total_amount=total_amount,
        comment=_normalize_optional_str(comment),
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
) -> tuple[Order, Payment, bool]:
    normalized_ext_id = _normalize_optional_str(external_payment_id)

    existing = _find_existing_payment(normalized_ext_id)
    if existing:
        return existing.order, existing, False

    try:
        order, payment = _create_order_with_payment_tx(
            customer=customer,
            daily_menu=daily_menu,
            source_bot=source_bot,
            delivery_type=delivery_type,
            delivery_address=delivery_address,
            delivery_run_id=delivery_run_id,
            order_data=order_data,
            payment_method=payment_method,
            external_payment_id=normalized_ext_id,
            comment=comment,
        )
        return order, payment, True
    except IntegrityError:
        existing = _find_existing_payment(normalized_ext_id)
        if existing:
            return existing.order, existing, False
        raise


ALLOWED_ORDER_STATUS_TRANSITIONS = {
    Order.Status.NEW: {Order.Status.CONFIRMED, Order.Status.COOKING, Order.Status.CANCELLED},
    Order.Status.CONFIRMED: {Order.Status.COOKING, Order.Status.CANCELLED},
    Order.Status.COOKING: {Order.Status.DELIVERING, Order.Status.COMPLETED, Order.Status.CANCELLED},
    Order.Status.DELIVERING: {Order.Status.COMPLETED, Order.Status.CANCELLED},
    Order.Status.COMPLETED: set(),
    Order.Status.CANCELLED: set(),
}


@transaction.atomic
def update_order_details(*, order_id: int, validated_data: dict) -> Order:
    order = (
        Order.objects.select_for_update()
        .select_related("daily_menu", "delivery_run")
        .filter(pk=order_id)
        .first()
    )
    if not order:
        raise OrderValidationError("Замовлення не знайдено.")

    if "status" in validated_data:
        new_status = validated_data["status"]
        if new_status != order.status:
            allowed = ALLOWED_ORDER_STATUS_TRANSITIONS.get(order.status, set())
            if new_status not in allowed:
                raise OrderValidationError(
                    f"Неможливо змінити статус замовлення з '{order.status}' на '{new_status}'."
                )
            order.status = new_status

    if "admin_note" in validated_data:
        order.admin_note = validated_data["admin_note"]

    if "delivery_address" in validated_data:
        normalized_addr = _normalize_optional_str(validated_data["delivery_address"])
        if order.delivery_type == Order.DeliveryType.DELIVERY and not normalized_addr:
            raise OrderValidationError("Для доставки необхідно вказати адресу.")
        order.delivery_address = (
            normalized_addr if order.delivery_type == Order.DeliveryType.DELIVERY else None
        )

    if "delivery_run" in validated_data:
        new_run = validated_data["delivery_run"]
        if order.delivery_type == Order.DeliveryType.PICKUP:
            order.delivery_run = None
        else:
            if new_run is None:
                raise OrderValidationError("Для доставки потрібно вказати рейс (delivery_run).")
            if new_run.pk != order.delivery_run_id:
                locked_run = validate_and_lock_run(
                    delivery_run_id=new_run.pk,
                    delivery_type=order.delivery_type,
                    daily_menu=order.daily_menu,
                )
                order.delivery_run = locked_run

    if "order_data" in validated_data:
        new_order_data = validated_data["order_data"]
        new_snapshot, new_total = _build_order_snapshot(
            menu_data=order.daily_menu.menu_data,
            order_data=new_order_data,
        )
        order.order_data = new_snapshot
        order.total_amount = new_total

        latest_payment = order.payments.order_by("-payment_id").first()
        if latest_payment and latest_payment.status == Payment.Status.PENDING:
            latest_payment.amount = new_total
            latest_payment.save(update_fields=["amount"])

    order.save()
    return order
