from collections import defaultdict
from datetime import date, datetime, time
from decimal import Decimal
from django.utils import timezone
from .models import Order, Payment


def _add_qty(counter: dict[str, dict], key: str, label: str, category: str, qty: int) -> None:
    if key not in counter:
        counter[key] = {
            "id": key,
            "name": label,
            "category": category,
            "qty": 0,
        }
    counter[key]["qty"] += qty


def _get_latest_payment(order: Order) -> Payment | None:
    payments = list(order.payments.all())
    if not payments:
        return None
    return max(payments, key=lambda p: p.payment_id)


def build_kitchen_and_finance_report(
    *,
    target_date: date | None = None,
    run_id: int | None = None,
    until_time: time | None = None,
) -> dict:
    local_now = timezone.localtime()
    report_date = target_date or local_now.date()

    orders_qs = (
        Order.objects.filter(daily_menu__menu_date=report_date)
        .exclude(status=Order.Status.CANCELLED)
        .select_related("daily_menu", "delivery_run")
        .prefetch_related("payments")
        .order_by("order_id")
    )

    if run_id is not None:
        orders_qs = orders_qs.filter(delivery_run_id=run_id)

    if until_time is not None:
        current_tz = timezone.get_current_timezone()
        cutoff_dt = timezone.make_aware(datetime.combine(report_date, until_time), current_tz)
        orders_qs = orders_qs.filter(created_at__lte=cutoff_dt)

    orders = list(orders_qs)

    items_summary: dict[str, dict] = {}
    combos_summary: dict[str, dict] = {}
    orders_by_status: dict[str, int] = defaultdict(int)

    total_revenue = Decimal("0.00")
    paid_amount = Decimal("0.00")
    pending_amount = Decimal("0.00")
    failed_amount = Decimal("0.00")
    refunded_amount = Decimal("0.00")

    by_method: dict[str, dict] = {
        Payment.Method.CASH: {
            "method": Payment.Method.CASH,
            "orders_count": 0,
            "amount": Decimal("0.00"),
        },
        Payment.Method.CARD_COURIER: {
            "method": Payment.Method.CARD_COURIER,
            "orders_count": 0,
            "amount": Decimal("0.00"),
        },
        Payment.Method.ONLINE: {
            "method": Payment.Method.ONLINE,
            "orders_count": 0,
            "amount": Decimal("0.00"),
        },
    }

    for order in orders:
        orders_by_status[order.status] += 1
        total_revenue += order.total_amount

        menu_data = order.daily_menu.menu_data or {}
        menu_items = menu_data.get("items") if isinstance(menu_data.get("items"), dict) else {}
        menu_combos = menu_data.get("combos") if isinstance(menu_data.get("combos"), dict) else {}
        order_data = order.order_data or {}

        for item in order_data.get("items") or []:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("id", "")).strip()
            qty = int(item.get("qty", 0))
            if item_id and qty > 0:
                meta = menu_items.get(item_id) if isinstance(menu_items.get(item_id), dict) else {}
                name = meta.get("name") or item.get("name") or item_id
                category = meta.get("category") or item.get("category") or "other"
                _add_qty(items_summary, item_id, name, category, qty)

        for combo in order_data.get("combos") or []:
            if not isinstance(combo, dict):
                continue
            combo_id = str(combo.get("id", "")).strip()
            qty = int(combo.get("qty", 0))
            if combo_id and qty > 0:
                meta = menu_combos.get(combo_id) if isinstance(menu_combos.get(combo_id), dict) else {}
                name = meta.get("name") or combo.get("name") or combo_id
                category = meta.get("category") or combo.get("category") or "combos"
                _add_qty(combos_summary, combo_id, name, category, qty)

        latest_payment = _get_latest_payment(order)
        if latest_payment:
            method_key = latest_payment.method
            if method_key in by_method:
                by_method[method_key]["orders_count"] += 1
                by_method[method_key]["amount"] += order.total_amount

            if latest_payment.status == Payment.Status.PAID:
                paid_amount += latest_payment.amount
            elif latest_payment.status == Payment.Status.PENDING:
                pending_amount += latest_payment.amount
            elif latest_payment.status == Payment.Status.FAILED:
                failed_amount += latest_payment.amount
            elif latest_payment.status == Payment.Status.REFUNDED:
                refunded_amount += latest_payment.amount

    orders_count = len(orders)
    avg_check = (
        (total_revenue / orders_count).quantize(Decimal("0.01"))
        if orders_count > 0
        else Decimal("0.00")
    )

    formatted_methods = [
        {
            "method": entry["method"],
            "orders_count": entry["orders_count"],
            "amount": str(entry["amount"].quantize(Decimal("0.01"))),
        }
        for entry in by_method.values()
    ]

    return {
        "date": report_date.isoformat(),
        "run_id": run_id,
        "until": until_time.strftime("%H:%M") if until_time else None,
        "generated_at": local_now.isoformat(),
        "kitchen": {
            "orders_count": orders_count,
            "items": sorted(items_summary.values(), key=lambda x: (x["category"], x["name"])),
            "combos": sorted(combos_summary.values(), key=lambda x: x["name"]),
        },
        "finance": {
            "total_revenue": str(total_revenue.quantize(Decimal("0.01"))),
            "average_check": str(avg_check),
            "paid_amount": str(paid_amount.quantize(Decimal("0.01"))),
            "pending_amount": str(pending_amount.quantize(Decimal("0.01"))),
            "failed_amount": str(failed_amount.quantize(Decimal("0.01"))),
            "refunded_amount": str(refunded_amount.quantize(Decimal("0.01"))),
            "orders_by_status": dict(orders_by_status),
            "by_payment_method": formatted_methods,
        },
    }