from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase, TestCase

from catalog.models import DailyMenu
from customers.models import Customer
from .models import Order, Payment
from .services import (
    OrderValidationError,
    build_order_data_snapshot,
    calculate_order_total,
    create_order_with_payment,
)


MENU_DATA = {
    "items": {
        "1": {"name": "Борщ", "price": 100, "category": "first"},
        "2": {"name": "Кола", "price": 40, "category": "drinks"},
        "3": {"name": "Салат", "price": 60, "category": "salads"},
    },
    "combos": {
        "10": {"name": "Комбо", "price": 120},
    },
}


class CalculateOrderTotalTests(SimpleTestCase):
    def test_items_use_menu_item_prices(self):
        total = calculate_order_total(
            MENU_DATA, {"items": [{"id": "1", "qty": 2}]}
        )
        self.assertEqual(total, Decimal("200.00"))

    def test_combo_uses_fixed_price_not_selected_items_sum(self):
        total = calculate_order_total(
            MENU_DATA,
            {
                "combos": [
                    {
                        "id": "10",
                        "qty": 1,
                        "items": [{"id": "1", "qty": 1}, {"id": "2", "qty": 1}],
                    }
                ]
            },
        )
        self.assertEqual(total, Decimal("120.00"))

    def test_mixed_order_sums_items_and_combos(self):
        total = calculate_order_total(
            MENU_DATA,
            {
                "items": [{"id": "1", "qty": 2}],
                "combos": [{"id": "10", "qty": 1}],
            },
        )
        self.assertEqual(total, Decimal("320.00"))

    def test_snapshot_contains_combo_fixed_price_and_selected_dishes(self):
        snapshot = build_order_data_snapshot(
            MENU_DATA,
            {
                "items": [{"id": "1", "qty": 2}],
                "combos": [
                    {
                        "id": "10",
                        "qty": 1,
                        "items": [{"id": "2", "qty": 1}, {"id": "3", "qty": 1}],
                    }
                ],
            },
        )
        self.assertEqual(snapshot["items"][0]["id"], "1")
        self.assertEqual(snapshot["items"][0]["price"], 100.0)
        self.assertEqual(snapshot["items"][0]["category"], "first")
        self.assertEqual(snapshot["items"][0]["qty"], 2)

        combo = snapshot["combos"][0]
        self.assertEqual(combo["id"], "10")
        self.assertEqual(combo["price"], 120.0)
        self.assertEqual(combo["qty"], 1)
        self.assertEqual([i["id"] for i in combo["items"]], ["2", "3"])
        self.assertEqual([i["category"] for i in combo["items"]], ["drinks", "salads"])
        self.assertEqual(combo["items"][0]["name"], "Кола")

    def test_combo_selected_dish_must_exist_in_menu(self):
        with self.assertRaises(OrderValidationError):
            calculate_order_total(
                MENU_DATA,
                {
                    "combos": [
                        {"id": "10", "qty": 1, "items": [{"id": "99", "qty": 1}]}
                    ]
                },
            )

    def test_old_dict_order_data_is_rejected(self):
        with self.assertRaises(OrderValidationError):
            calculate_order_total(MENU_DATA, {"items": {"1": 2}})

    def test_empty_order_is_rejected(self):
        with self.assertRaises(OrderValidationError):
            calculate_order_total(MENU_DATA, {})


class CreateOrderSnapshotTests(TestCase):
    def setUp(self):
        self.menu = DailyMenu.objects.create(
            menu_date=date(2026, 1, 10),
            menu_data=MENU_DATA,
            is_active=True,
        )
        self.customer = Customer.objects.create(
            full_name="Тестовий клієнт",
            phone_number="+380000000001",
        )

    def _create_order(self, order_data):
        return create_order_with_payment(
            customer=self.customer,
            daily_menu=self.menu,
            source_bot=Order.SourceBot.TELEGRAM,
            delivery_type=Order.DeliveryType.PICKUP,
            delivery_address=None,
            delivery_run_id=None,
            order_data=order_data,
            payment_method=Payment.Method.CASH,
        )

    def test_create_order_stores_snapshot_total_and_payment(self):
        order, payment, created = self._create_order(
            {
                "items": [{"id": "1", "qty": 2}],
                "combos": [
                    {
                        "id": "10",
                        "qty": 1,
                        "items": [{"id": "2", "qty": 1}, {"id": "3", "qty": 1}],
                    }
                ],
            }
        )

        self.assertTrue(created)
        self.assertEqual(order.total_amount, Decimal("320.00"))
        self.assertEqual(payment.amount, Decimal("320.00"))

        saved_combo = order.order_data["combos"][0]
        self.assertEqual(saved_combo["price"], 120.0)
        self.assertEqual([i["id"] for i in saved_combo["items"]], ["2", "3"])
        self.assertEqual(
            [i["category"] for i in saved_combo["items"]], ["drinks", "salads"]
        )

        saved_item = order.order_data["items"][0]
        self.assertEqual(saved_item["id"], "1")
        self.assertEqual(saved_item["category"], "first")
        self.assertEqual(saved_item["qty"], 2)

    def test_inactive_menu_is_rejected(self):
        self.menu.is_active = False
        self.menu.save(update_fields=["is_active"])

        with self.assertRaises(OrderValidationError):
            self._create_order({"items": [{"id": "1", "qty": 1}]})

        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
