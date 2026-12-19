import asyncio
import re
from decimal import Decimal
import httpx
from .api_client import BackendApiClient
from .config import load_config


CATEGORY_ORDER = ("first", "salads", "main", "sides", "drinks", "other")
CATEGORY_LABELS = {
    "first": "Перші страви",
    "salads": "Салати",
    "main": "Другі страви / Основні",
    "sides": "Гарніри",
    "drinks": "Напої",
    "other": "Інше",
}


def _normalize_category(value) -> str:
    return value if value in CATEGORY_LABELS else "other"


def _category_label(category: str) -> str:
    return CATEGORY_LABELS.get(_normalize_category(category), CATEGORY_LABELS["other"])


class TelegramClient:
    def __init__(self, token: str, timeout: float = 35.0) -> None:
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.timeout = timeout

    async def _call(self, method: str, payload: dict | None = None) -> dict:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/{method}", json=payload or {})
            resp.raise_for_status()
            data = resp.json()
            return data.get("result", {})

    async def get_updates(self, offset: int | None = None, poll_timeout: int = 25) -> list[dict]:
        params = {"timeout": poll_timeout, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            params["offset"] = offset
        async with httpx.AsyncClient(timeout=poll_timeout + 10.0) as client:
            resp = await client.get(f"{self.base_url}/getUpdates", params=params)
            resp.raise_for_status()
            data = resp.json()
            return data.get("result", [])

    async def send_message(self, chat_id: int | str, text: str, reply_markup: dict | None = None) -> None:
        payload: dict = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        await self._call("sendMessage", payload)

    async def edit_message(
        self,
        chat_id: int | str,
        message_id: int,
        text: str,
        reply_markup: dict | None = None,
    ) -> None:
        payload: dict = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        try:
            await self._call("editMessageText", payload)
        except httpx.HTTPStatusError:
            await self.send_message(chat_id, text, reply_markup=reply_markup)

    async def edit_reply_markup(self, chat_id: int | str, message_id: int, reply_markup: dict) -> None:
        try:
            await self._call(
                "editMessageReplyMarkup",
                {"chat_id": chat_id, "message_id": message_id, "reply_markup": reply_markup},
            )
        except httpx.HTTPStatusError:
            pass

    async def answer_callback(self, callback_query_id: str, text: str | None = None, show_alert: bool = False) -> None:
        payload: dict = {"callback_query_id": callback_query_id, "show_alert": show_alert}
        if text:
            payload["text"] = text
        try:
            await self._call("answerCallbackQuery", payload)
        except httpx.HTTPStatusError:
            pass


def _empty_cart(menu_id=None, menu_date: str | None = None) -> dict:
    return {
        "daily_menu_id": menu_id,
        "menu_date": menu_date,
        "items": [],
        "combos": [],
    }


def _extract_menu_catalog(raw_menu: dict) -> tuple[list[dict], list[dict], int | None, str | None]:
    menu_id = raw_menu.get("menu_id") or raw_menu.get("daily_menu_id") or raw_menu.get("id")
    menu_date = raw_menu.get("menu_date") or raw_menu.get("date")
    menu_data = raw_menu.get("menu_data") if isinstance(raw_menu.get("menu_data"), dict) else raw_menu

    raw_items = menu_data.get("items") or {}
    raw_combos = menu_data.get("combos") or {}

    items: list[dict] = []
    if isinstance(raw_items, dict):
        for k, v in raw_items.items():
            if isinstance(v, dict):
                items.append({
                    "id": str(v.get("id") or k),
                    "name": v.get("name") or str(k),
                    "price": Decimal(str(v.get("price", "0"))),
                    "category": _normalize_category(v.get("category")),
                })
    elif isinstance(raw_items, list):
        for v in raw_items:
            if isinstance(v, dict) and v.get("id") is not None:
                items.append({
                    "id": str(v["id"]),
                    "name": v.get("name") or str(v["id"]),
                    "price": Decimal(str(v.get("price", "0"))),
                    "category": _normalize_category(v.get("category")),
                })

    combos: list[dict] = []
    if isinstance(raw_combos, dict):
        for k, v in raw_combos.items():
            if isinstance(v, dict):
                combos.append({
                    "id": str(v.get("id") or k),
                    "name": v.get("name") or str(k),
                    "price": Decimal(str(v.get("price", "0"))),
                })
    elif isinstance(raw_combos, list):
        for v in raw_combos:
            if isinstance(v, dict) and v.get("id") is not None:
                combos.append({
                    "id": str(v["id"]),
                    "name": v.get("name") or str(v["id"]),
                    "price": Decimal(str(v.get("price", "0"))),
                })

    return items, combos, menu_id, menu_date


def _format_cart_text(cart: dict) -> str:
    lines: list[str] = ["🛒 <b>Ваш кошик</b>"]
    if cart.get("menu_date"):
        lines.append(f"📅 Дата меню: <b>{cart['menu_date']}</b>")

    total = Decimal("0.00")
    has_any = False

    for section_title, key in (("Страви", "items"), ("Комбо", "combos")):
        entries = cart.get(key) or []
        if entries:
            has_any = True
            lines.append(f"\n<b>{section_title}:</b>")
            for row in entries:
                line_sum = Decimal(str(row["price"])) * int(row["qty"])
                total += line_sum
                lines.append(f"• {row['name']} × {row['qty']} = <b>{line_sum} грн</b>")
                if key == "combos":
                    grouped: dict[str, list[str]] = {}
                    for selected in row.get("items") or []:
                        category = _normalize_category(selected.get("category"))
                        qty = int(selected.get("qty", 1))
                        qty_suffix = f" × {qty}" if qty > 1 else ""
                        grouped.setdefault(category, []).append(
                            f"{selected.get('name') or selected.get('id')}{qty_suffix}"
                        )
                    for category in CATEGORY_ORDER:
                        names = grouped.get(category)
                        if names:
                            lines.append(
                                f"   • {_category_label(category)}: {', '.join(names)}"
                            )

    if not has_any:
        lines.append("\nКошик порожній. Натисніть позицію в меню, щоб додати.")
        return "\n".join(lines)

    lines.append(f"\n💰 Орієнтовна сума: <b>{total.quantize(Decimal('0.01'))} грн</b>")
    lines.append("<i>Фінальну суму та доступність рейсу підтвердить сервер при оформленні.</i>")
    return "\n".join(lines)


def _line_key(line: dict) -> str:
    return str(line.get("line_id") or line["id"])


def _change_qty(cart: dict, kind: str, entry_id: str, delta: int, catalog_lookup: dict[tuple[str, str], dict]) -> None:
    bucket_key = "items" if kind == "item" else "combos"
    entries: list[dict] = list(cart.get(bucket_key) or [])
    target = next((x for x in entries if _line_key(x) == str(entry_id)), None)

    if target:
        new_qty = int(target["qty"]) + delta
        if new_qty <= 0:
            entries = [x for x in entries if _line_key(x) != str(entry_id)]
        else:
            target["qty"] = new_qty
    elif delta > 0:
        meta = catalog_lookup.get((kind, str(entry_id)))
        if meta:
            entries.append({
                "id": str(meta["id"]),
                "name": meta["name"],
                "price": str(meta["price"]),
                "qty": delta,
            })

    cart[bucket_key] = entries


def _add_combo_line(cart: dict, combo: dict, selected_items: list[dict]) -> None:
    entries: list[dict] = list(cart.get("combos") or [])
    used_keys = {_line_key(entry) for entry in entries}
    sequence = len(entries) + 1
    line_id = f"{combo['id']}#{sequence}"
    while line_id in used_keys:
        sequence += 1
        line_id = f"{combo['id']}#{sequence}"

    entries.append({
        "id": str(combo["id"]),
        "line_id": line_id,
        "name": combo["name"],
        "price": str(combo["price"]),
        "qty": 1,
        "items": selected_items,
    })
    cart["combos"] = entries


def _menu_keyboard(items: list[dict], combos: list[dict], cart: dict) -> dict:
    rows: list[list[dict]] = []
    item_qty_map = {str(x["id"]): x["qty"] for x in cart.get("items", [])}
    combo_qty_map: dict[str, int] = {}
    for line in cart.get("combos", []):
        combo_id = str(line["id"])
        combo_qty_map[combo_id] = combo_qty_map.get(combo_id, 0) + int(line.get("qty", 0))

    grouped_items: dict[str, list[dict]] = {}
    for item in items:
        grouped_items.setdefault(_normalize_category(item.get("category")), []).append(item)

    for category in CATEGORY_ORDER:
        category_items = grouped_items.get(category) or []
        if not category_items:
            continue
        rows.append([{"text": f"— {_category_label(category)} —", "callback_data": "noop"}])
        for item in category_items:
            item_id = str(item["id"])
            in_cart = item_qty_map.get(item_id, 0)
            badge = f" ({in_cart} шт)" if in_cart else ""
            rows.append([{"text": f"{item['name']} — {item['price']} грн{badge}", "callback_data": f"add:item:{item_id}"}])

    for combo in combos:
        combo_id = str(combo["id"])
        in_cart = combo_qty_map.get(combo_id, 0)
        badge = f" ({in_cart} шт)" if in_cart else ""
        rows.append([{"text": f"📦 {combo['name']} — {combo['price']} грн{badge}", "callback_data": f"add:combo:{combo_id}"}])

    total_count = sum(x["qty"] for x in cart.get("items", [])) + sum(x["qty"] for x in cart.get("combos", []))
    rows.append([
        {"text": f"🛒 Кошик ({total_count})", "callback_data": "cart:open"},
        {"text": "🗑 Очистити", "callback_data": "cart:clear"},
    ])
    return {"inline_keyboard": rows}


def _combo_selected_items(draft: dict, items: list[dict]) -> list[dict]:
    selected: list[dict] = []
    selections = draft.get("selections") or {}
    for category in CATEGORY_ORDER:
        item_id = selections.get(category)
        if not item_id:
            continue
        meta = next((item for item in items if str(item["id"]) == str(item_id)), None)
        if not meta:
            continue
        selected.append({
            "id": str(meta["id"]),
            "name": meta["name"],
            "price": str(meta["price"]),
            "category": category,
            "qty": 1,
        })
    return selected


def _combo_text(combo: dict, draft: dict, items: list[dict]) -> str:
    selections = draft.get("selections") or {}
    lines = [
        f"📦 <b>{combo['name']}</b>",
        f"💰 Фіксована ціна: <b>{combo['price']} грн</b>",
        "",
        "Оберіть страви з категорій (по одній страві на категорію):",
    ]
    for category in CATEGORY_ORDER:
        category_items = [item for item in items if _normalize_category(item.get("category")) == category]
        if not category_items:
            continue
        selected_id = selections.get(category)
        selected = next(
            (item for item in category_items if str(item["id"]) == str(selected_id)),
            None,
        )
        value = selected["name"] if selected else "не обрано"
        lines.append(f"• {_category_label(category)}: <b>{value}</b>")
    if not any(selections.values()):
        lines.append("\n<i>Оберіть хоча б одну страву, щоб додати комбо до кошика.</i>")
    return "\n".join(lines)


def _combo_categories_keyboard(combo: dict, draft: dict, items: list[dict]) -> dict:
    rows: list[list[dict]] = []
    selections = draft.get("selections") or {}
    combo_id = str(combo["id"])

    for category in CATEGORY_ORDER:
        category_items = [item for item in items if _normalize_category(item.get("category")) == category]
        if not category_items:
            continue
        selected_id = selections.get(category)
        selected = next(
            (item for item in category_items if str(item["id"]) == str(selected_id)),
            None,
        )
        label = selected["name"] if selected else "обрати"
        rows.append([{
            "text": f"{_category_label(category)}: {label}",
            "callback_data": f"cbo:c:{combo_id}:{category}",
        }])

    rows.append([{"text": "✅ Додати комбо до кошика", "callback_data": f"cbo:a:{combo_id}"}])
    rows.append([{"text": "⬅️ До меню", "callback_data": "cbo:x"}])
    return {"inline_keyboard": rows}


def _combo_items_keyboard(combo: dict, category: str, items: list[dict], draft: dict) -> dict:
    rows: list[list[dict]] = []
    selections = draft.get("selections") or {}
    selected_id = selections.get(category)
    combo_id = str(combo["id"])

    for item in items:
        if _normalize_category(item.get("category")) != category:
            continue
        prefix = "✅ " if str(item["id"]) == str(selected_id) else ""
        rows.append([{
            "text": f"{prefix}{item['name']} — {item['price']} грн",
            "callback_data": f"cbo:p:{combo_id}:{item['id']}",
        }])

    rows.append([{"text": "⬅️ Назад до категорій", "callback_data": f"cbo:o:{combo_id}"}])
    return {"inline_keyboard": rows}


def _cart_keyboard(cart: dict) -> dict:
    rows: list[list[dict]] = []
    for line in cart.get("items", []):
        line_id = _line_key(line)
        rows.append([
            {"text": f"➖ {line['name']}", "callback_data": f"dec:item:{line_id}"},
            {"text": f"{line['qty']} шт", "callback_data": "noop"},
            {"text": "➕", "callback_data": f"inc:item:{line_id}"},
        ])
    for line in cart.get("combos", []):
        line_id = _line_key(line)
        rows.append([
            {"text": f"➖ {line['name']}", "callback_data": f"dec:combo:{line_id}"},
            {"text": f"{line['qty']} шт", "callback_data": "noop"},
            {"text": "➕", "callback_data": f"inc:combo:{line_id}"},
        ])

    rows.append([
        {"text": "⬅️ До меню", "callback_data": "menu:back"},
        {"text": "🗑 Очистити", "callback_data": "cart:clear"},
    ])
    if cart.get("items") or cart.get("combos"):
        rows.append([{"text": "✅ Продовжити оформлення", "callback_data": "checkout:start"}])
    return {"inline_keyboard": rows}


def _delivery_type_keyboard() -> dict:
    return {
        "inline_keyboard": [
            [{"text": "🚚 Доставка", "callback_data": "dtype:delivery"}],
            [{"text": "🏃 Самовивіз", "callback_data": "dtype:pickup"}],
            [{"text": "⬅️ Назад до кошика", "callback_data": "cart:open"}],
        ]
    }


def _runs_keyboard(runs: list[dict]) -> dict:
    rows: list[list[dict]] = []
    for run in runs:
        run_id = run.get("run_id") or run.get("id")
        if run_id is None:
            continue
        label = run.get("title") or run.get("name") or f"Рейс #{run_id}"
        window = run.get("time_window") or run.get("scheduled_time") or ""
        text = f"🚐 {label} ({window})" if window else f"🚐 {label}"
        rows.append([{"text": text, "callback_data": f"run:{run_id}"}])
    rows.append([{"text": "⬅️ Змінити тип отримання", "callback_data": "checkout:start"}])
    return {"inline_keyboard": rows}


def _payment_keyboard() -> dict:
    return {
        "inline_keyboard": [
            [{"text": "💵 Готівка", "callback_data": "pay:cash"}],
            [{"text": "💳 Картка кур'єру", "callback_data": "pay:card_courier"}],
            [{"text": "🌐 Онлайн-оплата", "callback_data": "pay:online"}],
        ]
    }


def _normalize_phone(raw: str) -> str | None:
    """Нормалізує український номер до формату +380XXXXXXXXX."""
    if not isinstance(raw, str) or not raw.strip():
        return None

    digits = re.sub(r"\D", "", raw)
    if not digits:
        return None

    if len(digits) == 12 and digits.startswith("380"):
        normalized = f"+{digits}"
    elif len(digits) == 11 and digits.startswith("80"):
        normalized = f"+3{digits}"
    elif len(digits) == 10 and digits.startswith("0"):
        normalized = f"+38{digits}"
    elif len(digits) == 9:
        normalized = f"+380{digits}"
    else:
        return None

    return normalized if re.fullmatch(r"\+380\d{9}", normalized) else None


def _phone_keyboard() -> dict:
    return {
        "keyboard": [[{"text": "📱 Надіслати мій номер", "request_contact": True}]],
        "resize_keyboard": True,
        "one_time_keyboard": True,
    }


def _hide_keyboard() -> dict:
    return {"remove_keyboard": True}


async def main() -> None:
    cfg = load_config()
    tg = TelegramClient(token=cfg.bot_token)
    api = BackendApiClient(base_url=cfg.api_base_url, bot_token=cfg.bot_api_token)
    sessions: dict[int, dict] = {}
    offset: int | None = None

    def get_session(chat_id: int) -> dict:
        return sessions.setdefault(chat_id, {})

    def user_identity(user: dict | None, chat_id: int) -> tuple[str, str | None]:
        telegram_id = str(user.get("id", chat_id)) if user else str(chat_id)
        full_name = None
        if user:
            parts = [p for p in (user.get("first_name"), user.get("last_name")) if p]
            full_name = " ".join(parts) or user.get("username")
        return telegram_id, full_name

    async def load_known_phone(telegram_id: str) -> str | None:
        try:
            customers = await api.get_customers(telegram_id=telegram_id)
        except Exception:
            return None

        if isinstance(customers, dict):
            customers = customers.get("results") or []
        if not isinstance(customers, list):
            return None

        for customer in customers:
            if not isinstance(customer, dict):
                continue
            phone = _normalize_phone(customer.get("phone_number") or "")
            if phone:
                return phone
        return None

    async def prompt_phone(chat_id: int) -> None:
        get_session(chat_id)["awaiting_phone"] = True
        await tg.send_message(
            chat_id,
            "Поділіться номером телефону кнопкою нижче або введіть його вручну "
            "у форматі <b>+380XXXXXXXXX</b>.",
            reply_markup=_phone_keyboard(),
        )

    async def save_phone(chat_id: int, user: dict | None, phone: str) -> None:
        sess = get_session(chat_id)
        sess["phone_number"] = phone
        sess.pop("awaiting_phone", None)

        telegram_id, full_name = user_identity(user, chat_id)
        payload: dict = {"telegram_id": telegram_id, "phone_number": phone}
        if full_name:
            payload["full_name"] = full_name
        try:
            await api.upsert_customer(payload)
        except Exception:
            pass

        await tg.send_message(
            chat_id,
            f"✅ Номер телефону збережено: <b>{phone}</b>",
            reply_markup=_hide_keyboard(),
        )
        if sess.get("delivery_type"):
            await tg.send_message(
                chat_id,
                "Оберіть спосіб оплати:",
                reply_markup=_payment_keyboard(),
            )
        else:
            await tg.send_message(
                chat_id,
                "Тепер можете відкрити меню командою /menu.",
            )

    async def show_menu(chat_id: int, message_id: int | None = None) -> None:
        try:
            raw_menu = await api.get_menu()
        except Exception:
            text = "Не вдалося завантажити меню з сервера. Спробуйте ще раз трохи пізніше."
            if message_id:
                await tg.edit_message(chat_id, message_id, text)
            else:
                await tg.send_message(chat_id, text)
            return

        items, combos, menu_id, menu_date = _extract_menu_catalog(raw_menu)
        sess = get_session(chat_id)
        cart = sess.get("cart")
        if not cart or (menu_id and cart.get("daily_menu_id") != menu_id):
            cart = _empty_cart(menu_id=menu_id, menu_date=menu_date)

        catalog_cache = {
            ("item", x["id"]): {
                "id": x["id"],
                "name": x["name"],
                "price": str(x["price"]),
                "category": _normalize_category(x.get("category")),
            }
            for x in items
        }
        catalog_cache.update({
            ("combo", x["id"]): {"id": x["id"], "name": x["name"], "price": str(x["price"])}
            for x in combos
        })

        sess["cart"] = cart
        sess["catalog_cache"] = catalog_cache
        sess["items"] = items
        sess["combos"] = combos
        sess.pop("combo_draft", None)
        for k in ("delivery_type", "delivery_run_id", "delivery_address"):
            sess.pop(k, None)

        header = "🍽 <b>Меню «Піца Йола» (Львів)</b>"
        if menu_date:
            header += f"\n📅 Дата: <b>{menu_date}</b>"
        if not items and not combos:
            header += "\n\nНаразі позицій у меню немає."

        kb = _menu_keyboard(items, combos, cart)
        if message_id:
            await tg.edit_message(chat_id, message_id, header, reply_markup=kb)
        else:
            await tg.send_message(chat_id, header, reply_markup=kb)

    async def submit_order(chat_id: int, user: dict | None, payment_method: str) -> None:
        sess = get_session(chat_id)
        cart = sess.get("cart") or _empty_cart()
        if not (cart.get("items") or cart.get("combos")):
            await tg.send_message(chat_id, "Кошик порожній. Почніть з /menu.")
            sessions[chat_id] = {}
            return

        order_data: dict = {}
        order_items = [
            {"id": str(item["id"]), "qty": int(item["qty"])}
            for item in (cart.get("items") or [])
        ]
        order_combos: list[dict] = []
        for line in cart.get("combos") or []:
            selected_items = []
            for selected in line.get("items") or []:
                selected_items.append({
                    "id": str(selected["id"]),
                    "qty": int(selected.get("qty", 1)),
                    "category": _normalize_category(selected.get("category")),
                })
            order_combos.append({
                "id": str(line["id"]),
                "qty": int(line["qty"]),
                "price": str(line["price"]),
                "items": selected_items,
            })
        if order_items:
            order_data["items"] = order_items
        if order_combos:
            order_data["combos"] = order_combos

        full_name = None
        telegram_id = str(chat_id)
        if user:
            telegram_id = str(user.get("id", chat_id))
            parts = [p for p in (user.get("first_name"), user.get("last_name")) if p]
            full_name = " ".join(parts) or user.get("username")

        payload = {
            "source_bot": "telegram",
            "telegram_id": telegram_id,
            "full_name": full_name,
            "phone_number": sess.get("phone_number"),
            "daily_menu_id": cart.get("daily_menu_id"),
            "delivery_run_id": sess.get("delivery_run_id"),
            "delivery_type": sess.get("delivery_type", "pickup"),
            "delivery_address": sess.get("delivery_address"),
            "order_data": order_data,
            "payment_method": payment_method,
        }

        status_code, resp_data = await api.create_order(payload)
        if status_code in (200, 201):
            order_id = resp_data.get("order_id") or resp_data.get("id") or "—"
            total_amount = resp_data.get("total_amount", "—")
            status_label = resp_data.get("status", "new")
            payment_status = resp_data.get("payment_status", "pending")
            sessions[chat_id] = {}
            await tg.send_message(
                chat_id,
                f"✅ Замовлення <b>#{order_id}</b> створено!\n"
                f"💰 Сума: <b>{total_amount} грн</b>\n"
                f"📌 Статус замовлення: <b>{status_label}</b>\n"
                f"💳 Статус оплати: <b>{payment_status}</b>",
            )
        else:
            detail = resp_data.get("detail") if isinstance(resp_data, dict) else resp_data
            await tg.send_message(
                chat_id,
                f"⚠️ Не вдалося оформити замовлення ({status_code}):\n<code>{detail or 'Помилка запиту'}</code>",
            )

    while True:
        try:
            updates = await tg.get_updates(offset=offset)
        except Exception:
            await asyncio.sleep(2)
            continue

        for upd in updates:
            offset = int(upd["update_id"]) + 1

            if "message" in upd:
                msg = upd["message"]
                chat_id = int(msg["chat"]["id"])
                user = msg.get("from")
                contact = msg.get("contact")

                if contact:
                    contact_user_id = contact.get("user_id")
                    if (
                        user
                        and contact_user_id is not None
                        and str(contact_user_id) != str(user.get("id"))
                    ):
                        await tg.send_message(
                            chat_id,
                            "Надішліть, будь ласка, свій номер телефону кнопкою нижче.",
                            reply_markup=_phone_keyboard(),
                        )
                        continue

                    normalized = _normalize_phone(contact.get("phone_number") or "")
                    if not normalized:
                        await tg.send_message(
                            chat_id,
                            "Не вдалося розпізнати номер. Надішліть контакт ще раз або "
                            "введіть номер у форматі <b>+380XXXXXXXXX</b>.",
                            reply_markup=_phone_keyboard(),
                        )
                        continue

                    await save_phone(chat_id, user, normalized)
                    continue

                text = (msg.get("text") or "").strip()
                if not text:
                    continue

                if text.startswith("/start"):
                    previous = sessions.get(chat_id) or {}
                    known_phone = previous.get("phone_number")
                    sessions[chat_id] = (
                        {"phone_number": known_phone} if known_phone else {}
                    )
                    telegram_id, _ = user_identity(user, chat_id)
                    if not known_phone:
                        known_phone = await load_known_phone(telegram_id)
                        if known_phone:
                            get_session(chat_id)["phone_number"] = known_phone

                    greeting = (
                        "Привіт! Це бот <b>«Піца Йола» (Львів)</b>.\n"
                        "Команда /menu — відкрити меню та зібрати кошик.\n"
                        "Якщо напишете довільне повідомлення — передам його адміністратору."
                    )
                    if known_phone:
                        await tg.send_message(
                            chat_id,
                            f"{greeting}\n\nВаш номер телефону: <b>{known_phone}</b>.",
                            reply_markup=_hide_keyboard(),
                        )
                    else:
                        await tg.send_message(chat_id, greeting)
                        await prompt_phone(chat_id)
                    continue

                if text.startswith("/menu"):
                    await show_menu(chat_id)
                    continue

                sess = get_session(chat_id)
                delivery_type = sess.get("delivery_type")
                delivery_address = sess.get("delivery_address")
                phone_number = sess.get("phone_number")

                if delivery_type == "delivery" and not delivery_address:
                    if len(text) < 4:
                        await tg.send_message(chat_id, "Адреса занадто коротка. Введіть коректну адресу доставки:")
                        continue
                    sess["delivery_address"] = text
                    if phone_number:
                        await tg.send_message(
                            chat_id,
                            "Оберіть спосіб оплати:",
                            reply_markup=_payment_keyboard(),
                        )
                    else:
                        await prompt_phone(chat_id)
                    continue

                if not phone_number and (
                    sess.get("awaiting_phone")
                    or delivery_type in ("delivery", "pickup")
                ):
                    normalized = _normalize_phone(text)
                    if not normalized:
                        await tg.send_message(
                            chat_id,
                            "Некоректний номер телефону. Надішліть номер кнопкою нижче "
                            "або введіть у форматі <b>+380XXXXXXXXX</b>.",
                            reply_markup=_phone_keyboard(),
                        )
                        continue
                    await save_phone(chat_id, user, normalized)
                    continue

                payload = {
                    "source_bot": "telegram",
                    "sender_external_id": str(user["id"]) if user and "id" in user else str(chat_id),
                    "raw_text": text,
                    "payload_json": {"chat_id": chat_id, "message_id": msg.get("message_id")},
                }
                status_code, _ = await api.report_unrecognized_message(payload)
                if status_code in (200, 201):
                    await tg.send_message(chat_id, "Дякую! Передав ваше повідомлення адміністратору.")
                else:
                    await tg.send_message(chat_id, "Не вдалося зареєструвати звернення, спробуйте ще раз трохи пізніше.")

            elif "callback_query" in upd:
                cb = upd["callback_query"]
                cb_id = cb["id"]
                data_str = cb.get("data") or ""
                msg = cb.get("message") or {}
                chat_id = int(msg["chat"]["id"])
                message_id = int(msg["message_id"])
                user = cb.get("from")
                sess = get_session(chat_id)

                if data_str == "noop":
                    await tg.answer_callback(cb_id)
                    continue

                if data_str.startswith("add:"):
                    _, kind, entry_id = data_str.split(":", 2)
                    cart = sess.get("cart") or _empty_cart()
                    if kind == "combo":
                        items = sess.get("items") or []
                        combos = sess.get("combos") or []
                        if not items or not combos:
                            try:
                                raw_menu = await api.get_menu(menu_date=cart.get("menu_date"))
                                items, combos, menu_id, menu_date = _extract_menu_catalog(raw_menu)
                                if cart.get("daily_menu_id") is None:
                                    cart["daily_menu_id"] = menu_id
                                    cart["menu_date"] = menu_date
                                sess["items"] = items
                                sess["combos"] = combos
                            except Exception:
                                await tg.answer_callback(cb_id, "Не вдалося завантажити меню", show_alert=True)
                                continue
                        combo = next((x for x in combos if str(x["id"]) == str(entry_id)), None)
                        if not combo:
                            await tg.answer_callback(cb_id, "Комбо не знайдено", show_alert=True)
                            continue
                        if not items:
                            await tg.answer_callback(cb_id, "У меню немає страв для вибору", show_alert=True)
                            continue
                        draft = {"combo_id": str(combo["id"]), "selections": {}}
                        sess["combo_draft"] = draft
                        sess["cart"] = cart
                        await tg.edit_message(
                            chat_id,
                            message_id,
                            _combo_text(combo, draft, items),
                            reply_markup=_combo_categories_keyboard(combo, draft, items),
                        )
                        await tg.answer_callback(cb_id)
                        continue

                    catalog_cache = sess.get("catalog_cache") or {}
                    _change_qty(cart, kind, entry_id, delta=1, catalog_lookup=catalog_cache)
                    sess["cart"] = cart
                    try:
                        raw_menu = await api.get_menu(menu_date=cart.get("menu_date"))
                        items, combos, _, _ = _extract_menu_catalog(raw_menu)
                        sess["items"] = items
                        sess["combos"] = combos
                        await tg.edit_reply_markup(chat_id, message_id, _menu_keyboard(items, combos, cart))
                    except Exception:
                        pass
                    await tg.answer_callback(cb_id, "Додано до кошика")
                    continue

                if data_str.startswith("cbo:"):
                    parts = data_str.split(":")
                    action = parts[1] if len(parts) > 1 else ""
                    items = sess.get("items") or []
                    combos = sess.get("combos") or []
                    cart = sess.get("cart") or _empty_cart()

                    if action == "x":
                        sess.pop("combo_draft", None)
                        await show_menu(chat_id, message_id=message_id)
                        await tg.answer_callback(cb_id)
                        continue

                    if len(parts) < 3:
                        await tg.answer_callback(cb_id)
                        continue

                    combo_id = parts[2]
                    combo = next((x for x in combos if str(x["id"]) == str(combo_id)), None)
                    if not combo:
                        await tg.answer_callback(cb_id, "Комбо не знайдено", show_alert=True)
                        continue

                    draft = sess.get("combo_draft")
                    if not draft or str(draft.get("combo_id")) != str(combo_id):
                        draft = {"combo_id": str(combo_id), "selections": {}}
                    draft.setdefault("selections", {})
                    sess["combo_draft"] = draft

                    if action == "o":
                        await tg.edit_message(
                            chat_id,
                            message_id,
                            _combo_text(combo, draft, items),
                            reply_markup=_combo_categories_keyboard(combo, draft, items),
                        )
                        await tg.answer_callback(cb_id)
                        continue

                    if action == "c" and len(parts) >= 4:
                        category = _normalize_category(parts[3])
                        await tg.edit_message(
                            chat_id,
                            message_id,
                            _combo_text(combo, draft, items),
                            reply_markup=_combo_items_keyboard(combo, category, items, draft),
                        )
                        await tg.answer_callback(cb_id)
                        continue

                    if action == "p" and len(parts) >= 4:
                        item_id = parts[3]
                        item = next((x for x in items if str(x["id"]) == str(item_id)), None)
                        if not item:
                            await tg.answer_callback(cb_id, "Страву не знайдено", show_alert=True)
                            continue
                        category = _normalize_category(item.get("category"))
                        draft["selections"][category] = str(item_id)
                        sess["combo_draft"] = draft
                        await tg.edit_message(
                            chat_id,
                            message_id,
                            _combo_text(combo, draft, items),
                            reply_markup=_combo_categories_keyboard(combo, draft, items),
                        )
                        await tg.answer_callback(cb_id, "Страву обрано")
                        continue

                    if action == "a":
                        selected_items = _combo_selected_items(draft, items)
                        if not selected_items:
                            await tg.answer_callback(
                                cb_id,
                                "Оберіть хоча б одну страву для комбо",
                                show_alert=True,
                            )
                            continue
                        _add_combo_line(cart, combo, selected_items)
                        sess["cart"] = cart
                        sess.pop("combo_draft", None)
                        await show_menu(chat_id, message_id=message_id)
                        await tg.answer_callback(cb_id, "Комбо додано до кошика")
                        continue

                    await tg.answer_callback(cb_id)
                    continue

                if data_str == "cart:open":
                    cart = sess.get("cart") or _empty_cart()
                    await tg.edit_message(chat_id, message_id, _format_cart_text(cart), reply_markup=_cart_keyboard(cart))
                    await tg.answer_callback(cb_id)
                    continue

                if data_str.startswith(("inc:", "dec:")):
                    action, kind, entry_id = data_str.split(":", 2)
                    delta = 1 if action == "inc" else -1
                    cart = sess.get("cart") or _empty_cart()
                    catalog_cache = sess.get("catalog_cache") or {}
                    _change_qty(cart, kind, entry_id, delta=delta, catalog_lookup=catalog_cache)
                    sess["cart"] = cart
                    await tg.edit_message(chat_id, message_id, _format_cart_text(cart), reply_markup=_cart_keyboard(cart))
                    await tg.answer_callback(cb_id)
                    continue

                if data_str == "cart:clear":
                    old_cart = sess.get("cart") or {}
                    sess["cart"] = _empty_cart(menu_id=old_cart.get("daily_menu_id"), menu_date=old_cart.get("menu_date"))
                    await show_menu(chat_id, message_id=message_id)
                    await tg.answer_callback(cb_id, "Кошик очищено")
                    continue

                if data_str == "menu:back":
                    await show_menu(chat_id, message_id=message_id)
                    await tg.answer_callback(cb_id)
                    continue

                if data_str == "checkout:start":
                    cart = sess.get("cart") or _empty_cart()
                    if not (cart.get("items") or cart.get("combos")):
                        await tg.answer_callback(cb_id, "Кошик порожній", show_alert=True)
                        continue
                    await tg.edit_message(chat_id, message_id, "Оберіть спосіб отримання замовлення:", reply_markup=_delivery_type_keyboard())
                    await tg.answer_callback(cb_id)
                    continue

                if data_str.startswith("dtype:"):
                    dtype = data_str.split(":", 1)[1]
                    cart = sess.get("cart") or _empty_cart()
                    if dtype == "delivery":
                        try:
                            runs_resp = await api.get_runs(run_date=cart.get("menu_date"))
                        except Exception:
                            await tg.answer_callback(cb_id, "Не вдалося завантажити рейси", show_alert=True)
                            continue
                        runs = runs_resp.get("results") if isinstance(runs_resp, dict) and "results" in runs_resp else runs_resp
                        if not isinstance(runs, list) or not runs:
                            await tg.answer_callback(cb_id, "Немає доступних рейсів доставки на цю дату", show_alert=True)
                            continue
                        sess["delivery_type"] = "delivery"
                        await tg.edit_message(chat_id, message_id, "Оберіть доступний рейс доставки:", reply_markup=_runs_keyboard(runs))
                    else:
                        sess["delivery_type"] = "pickup"
                        sess.pop("delivery_run_id", None)
                        sess.pop("delivery_address", None)
                        if sess.get("phone_number"):
                            await tg.edit_message(
                                chat_id,
                                message_id,
                                "Оберіть спосіб оплати:",
                                reply_markup=_payment_keyboard(),
                            )
                        else:
                            await tg.edit_message(
                                chat_id,
                                message_id,
                                "Щоб продовжити, надішліть номер телефону.",
                            )
                            await prompt_phone(chat_id)
                    await tg.answer_callback(cb_id)
                    continue

                if data_str.startswith("run:"):
                    run_id_raw = data_str.split(":", 1)[1]
                    sess["delivery_run_id"] = int(run_id_raw) if run_id_raw.isdigit() else run_id_raw
                    await tg.edit_message(chat_id, message_id, "Введіть адресу доставки у Львові (вулиця, будинок, квартира/під'їзд):")
                    await tg.answer_callback(cb_id)
                    continue

                if data_str.startswith("pay:"):
                    method = data_str.split(":", 1)[1]
                    await tg.edit_message(chat_id, message_id, "⏳ Створюю замовлення...")
                    await submit_order(chat_id, user, payment_method=method)
                    await tg.answer_callback(cb_id)
                    continue


if __name__ == "__main__":
    asyncio.run(main())