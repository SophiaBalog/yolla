import base64
import hashlib
import json
from decimal import Decimal
from django.conf import settings
from .models import Order, Payment
from .services import OrderValidationError, update_payment_status


def _sign_liqpay_data(data_b64: str, private_key: str) -> str:
    raw = f"{private_key}{data_b64}{private_key}".encode("utf-8")
    digest = hashlib.sha1(raw).digest()
    return base64.b64encode(digest).decode("utf-8")


def build_liqpay_payment_payload(
    *,
    order: Order,
    payment: Payment,
    result_url: str | None = None,
    server_url: str | None = None,
) -> dict:
    public_key = getattr(settings, "LIQPAY_PUBLIC_KEY", "")
    private_key = getattr(settings, "LIQPAY_PRIVATE_KEY", "")
    if not public_key or not private_key:
        raise OrderValidationError("Не налаштовано ключі LiqPay (LIQPAY_PUBLIC_KEY / LIQPAY_PRIVATE_KEY).")

    payload = {
        "public_key": public_key,
        "version": "3",
        "action": "pay",
        "amount": str(Decimal(payment.amount).quantize(Decimal("0.01"))),
        "currency": "UAH",
        "description": f"Оплата замовлення #{order.order_id} — Pizza Yola Lviv",
        "order_id": str(order.order_id),
    }
    if result_url:
        payload["result_url"] = result_url
    if server_url:
        payload["server_url"] = server_url

    data_b64 = base64.b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode("utf-8")
    signature = _sign_liqpay_data(data_b64, private_key)
    return {
        "data": data_b64,
        "signature": signature,
        "checkout_url": "https://www.liqpay.ua/api/3/checkout",
    }


def parse_liqpay_callback(data_b64: str, signature: str) -> dict:
    private_key = getattr(settings, "LIQPAY_PRIVATE_KEY", "")
    if not private_key:
        raise OrderValidationError("Не налаштовано LIQPAY_PRIVATE_KEY.")

    expected_signature = _sign_liqpay_data(data_b64, private_key)
    if not signature or signature != expected_signature:
        raise OrderValidationError("Невалідний підпис LiqPay callback.")

    try:
        decoded = base64.b64decode(data_b64).decode("utf-8")
        parsed = json.loads(decoded)
    except Exception as exc:
        raise OrderValidationError("Некоректні дані у LiqPay callback.") from exc

    if not isinstance(parsed, dict):
        raise OrderValidationError("Очікувався JSON-об'єкт у callback LiqPay.")
    return parsed


def process_liqpay_callback(data_b64: str, signature: str) -> Payment:
    parsed = parse_liqpay_callback(data_b64, signature)

    raw_order_id = parsed.get("order_id")
    if not raw_order_id or not str(raw_order_id).isdigit():
        raise OrderValidationError("Відсутній або некоректний order_id у callback LiqPay.")

    order = Order.objects.filter(pk=int(raw_order_id)).first()
    if not order:
        raise OrderValidationError("Замовлення з callback LiqPay не знайдено.")

    payment = order.payments.order_by("-payment_id").first()
    if not payment:
        raise OrderValidationError("Платіж для замовлення не знайдено.")

    liqpay_status = str(parsed.get("status", "")).lower()
    external_id = (
        str(parsed.get("payment_id") or parsed.get("transaction_id") or "").strip() or None
    )

    if liqpay_status in {"success", "sandbox"}:
        return update_payment_status(
            payment=payment,
            new_status=Payment.Status.PAID,
            external_payment_id=external_id,
        )
    if liqpay_status in {"failure", "error"}:
        return update_payment_status(
            payment=payment,
            new_status=Payment.Status.FAILED,
            external_payment_id=external_id,
        )

    return payment
