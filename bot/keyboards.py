from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def build_menu_keyboard(items: list[dict], combos: list[dict], cart: dict) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    item_qty_map = {str(x["id"]): x["qty"] for x in cart.get("items", [])}
    combo_qty_map = {str(x["id"]): x["qty"] for x in cart.get("combos", [])}

    for item in items:
        item_id = str(item["id"])
        in_cart = item_qty_map.get(item_id, 0)
        badge = f" ({in_cart} шт)" if in_cart else ""
        rows.append([
            InlineKeyboardButton(
                text=f"🍕 {item['name']} — {item['price']} грн{badge}",
                callback_data=f"add:item:{item_id}",
            )
        ])

    for combo in combos:
        combo_id = str(combo["id"])
        in_cart = combo_qty_map.get(combo_id, 0)
        badge = f" ({in_cart} шт)" if in_cart else ""
        rows.append([
            InlineKeyboardButton(
                text=f"📦 {combo['name']} — {combo['price']} грн{badge}",
                callback_data=f"add:combo:{combo_id}",
            )
        ])

    total_count = sum(x["qty"] for x in cart.get("items", [])) + sum(
        x["qty"] for x in cart.get("combos", [])
    )
    rows.append([
        InlineKeyboardButton(text=f"🛒 Кошик ({total_count})", callback_data="cart:open"),
        InlineKeyboardButton(text="🗑 Очистити", callback_data="cart:clear"),
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_cart_keyboard(cart: dict) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    for line in cart.get("items", []):
        line_id = str(line["id"])
        rows.append([
            InlineKeyboardButton(text=f"➖ {line['name']}", callback_data=f"dec:item:{line_id}"),
            InlineKeyboardButton(text=f"{line['qty']} шт", callback_data="noop"),
            InlineKeyboardButton(text="➕", callback_data=f"inc:item:{line_id}"),
        ])

    for line in cart.get("combos", []):
        line_id = str(line["id"])
        rows.append([
            InlineKeyboardButton(text=f"➖ {line['name']}", callback_data=f"dec:combo:{line_id}"),
            InlineKeyboardButton(text=f"{line['qty']} шт", callback_data="noop"),
            InlineKeyboardButton(text="➕", callback_data=f"inc:combo:{line_id}"),
        ])

    rows.append([
        InlineKeyboardButton(text="⬅️ До меню", callback_data="menu:back"),
        InlineKeyboardButton(text="🗑 Очистити", callback_data="cart:clear"),
    ])

    has_items = bool(cart.get("items") or cart.get("combos"))
    if has_items:
        rows.append([
            InlineKeyboardButton(text="✅ Продовжити оформлення", callback_data="checkout:start"),
        ])

    return InlineKeyboardMarkup(inline_keyboard=rows)
