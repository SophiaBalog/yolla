from datetime import datetime
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from catalog.models import DailyMenu, DeliveryRun
from catalog.services import resolve_target_menu_date
from .models import BotUnrecognizedMessage, Order
from .reports import build_kitchen_and_finance_report
from .serializers import (
    CourierRunOrderSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    OrderUpdateSerializer,
    UnrecognizedMessageSerializer,
)
from .services import (
    OrderValidationError,
    create_order_with_payment,
    get_or_create_customer_from_payload,
    update_order_details,
)


def _parse_positive_int(raw_value: str | None, param_name: str) -> int | None:
    if raw_value is None or raw_value == "":
        return None
    if not raw_value.isdigit() or int(raw_value) <= 0:
        raise OrderValidationError(f"Параметр '{param_name}' має бути додатнім цілим числом.")
    return int(raw_value)


def _parse_iso_date(raw_value: str | None, param_name: str = "date"):
    if raw_value is None or raw_value == "":
        return None
    parsed = parse_date(raw_value)
    if parsed is None:
        raise OrderValidationError(f"Параметр '{param_name}' має бути у форматі YYYY-MM-DD.")
    return parsed


def _parse_hhmm_time(raw_value: str | None, param_name: str = "until"):
    if raw_value is None or raw_value == "":
        return None
    try:
        return datetime.strptime(raw_value.strip(), "%H:%M").time()
    except ValueError as exc:
        raise OrderValidationError(f"Параметр '{param_name}' має бути у форматі HH:MM.") from exc


class OrderListCreateView(APIView):
    def get(self, request):
        try:
            run_id = _parse_positive_int(request.query_params.get("run_id"), "run_id")
            menu_date = _parse_iso_date(request.query_params.get("date"), "date")
        except OrderValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        order_status = request.query_params.get("status")
        if order_status and order_status not in Order.Status.values:
            return Response(
                {"detail": f"Некоректний статус замовлення: '{order_status}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = (
            Order.objects.select_related("customer", "daily_menu", "delivery_run")
            .prefetch_related("payments")
            .order_by("-created_at")
        )

        if order_status:
            queryset = queryset.filter(status=order_status)
        if run_id is not None:
            queryset = queryset.filter(delivery_run_id=run_id)
        if menu_date is not None:
            queryset = queryset.filter(daily_menu__menu_date=menu_date)

        return Response(OrderSerializer(queryset, many=True).data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        menu_id = data.get("daily_menu_id")
        if menu_id:
            daily_menu = DailyMenu.objects.filter(pk=menu_id).first()
        else:
            target_date, _ = resolve_target_menu_date()
            daily_menu = DailyMenu.objects.filter(menu_date=target_date, is_active=True).first()

        if not daily_menu:
            return Response(
                {"detail": "Активне денне меню не знайдено."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            customer = get_or_create_customer_from_payload(data)
            order, payment, created = create_order_with_payment(
                customer=customer,
                daily_menu=daily_menu,
                source_bot=data["source_bot"],
                delivery_type=data["delivery_type"],
                delivery_address=data.get("delivery_address"),
                delivery_run_id=data.get("delivery_run_id"),
                order_data=data["order_data"],
                payment_method=data["payment_method"],
                external_payment_id=data.get("external_payment_id"),
                comment=data.get("comment"),
            )
        except OrderValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        payload = OrderSerializer(order).data
        payload["payment_status"] = payment.status
        return Response(
            payload,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class OrderDetailUpdateView(APIView):
    def get(self, request, order_id: int):
        order = (
            Order.objects.select_related("customer", "daily_menu", "delivery_run")
            .prefetch_related("payments")
            .filter(pk=order_id)
            .first()
        )
        if not order:
            return Response({"detail": "Замовлення не знайдено."}, status=status.HTTP_404_NOT_FOUND)
        return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)

    def patch(self, request, order_id: int):
        order = Order.objects.filter(pk=order_id).first()
        if not order:
            return Response({"detail": "Замовлення не знайдено."}, status=status.HTTP_404_NOT_FOUND)

        serializer = OrderUpdateSerializer(order, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        try:
            updated_order = update_order_details(
                order_id=order_id,
                validated_data=serializer.validated_data,
            )
        except OrderValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(OrderSerializer(updated_order).data, status=status.HTTP_200_OK)


class RunOrdersView(APIView):
    def get(self, request, run_id: int):
        run = DeliveryRun.objects.select_related("zone", "courier").filter(pk=run_id).first()
        if not run:
            return Response({"detail": "Рейс доставки не знайдено."}, status=status.HTTP_404_NOT_FOUND)

        orders = (
            Order.objects.filter(delivery_run_id=run_id)
            .exclude(status=Order.Status.CANCELLED)
            .select_related("customer", "delivery_run")
            .prefetch_related("payments")
            .order_by("order_id")
        )

        return Response(
            {
                "run": {
                    "run_id": run.run_id,
                    "run_date": run.run_date,
                    "run_no": run.run_no,
                    "zone": run.zone.name,
                    "courier_id": run.courier_id,
                    "departs_at": run.departs_at,
                    "status": run.status,
                },
                "orders": CourierRunOrderSerializer(orders, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class UnrecognizedMessageListCreateView(APIView):
    def get(self, request):
        queryset = (
            BotUnrecognizedMessage.objects.select_related("customer", "resolved_order")
            .order_by("-created_at")
        )
        msg_status = request.query_params.get("status")
        if msg_status:
            if msg_status not in BotUnrecognizedMessage.Status.values:
                return Response(
                    {"detail": f"Некоректний статус повідомлення: '{msg_status}'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(status=msg_status)
        return Response(UnrecognizedMessageSerializer(queryset, many=True).data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = UnrecognizedMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = serializer.save(
            status=BotUnrecognizedMessage.Status.NEW,
            resolved_order=None,
            resolved_at=None,
        )
        return Response(UnrecognizedMessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class UnrecognizedMessageUpdateView(APIView):
    def patch(self, request, message_id: int):
        msg = BotUnrecognizedMessage.objects.filter(pk=message_id).first()
        if not msg:
            return Response({"detail": "Повідомлення не знайдено."}, status=status.HTTP_404_NOT_FOUND)

        serializer = UnrecognizedMessageSerializer(msg, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()

        closed_statuses = {
            BotUnrecognizedMessage.Status.CONVERTED_TO_ORDER,
            BotUnrecognizedMessage.Status.RESOLVED,
        }
        if updated.status in closed_statuses and not updated.resolved_at:
            updated.resolved_at = timezone.now()
            updated.save(update_fields=["resolved_at"])
        elif updated.status not in closed_statuses and updated.resolved_at is not None:
            updated.resolved_at = None
            updated.save(update_fields=["resolved_at"])

        return Response(UnrecognizedMessageSerializer(updated).data, status=status.HTTP_200_OK)


class KitchenFinanceReportView(APIView):
    def get(self, request):
        try:
            target_date = _parse_iso_date(request.query_params.get("date"), "date")
            run_id = _parse_positive_int(request.query_params.get("run_id"), "run_id")
            until_time = _parse_hhmm_time(request.query_params.get("until"), "until")
        except OrderValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        report = build_kitchen_and_finance_report(
            target_date=target_date,
            run_id=run_id,
            until_time=until_time,
        )
        return Response(report, status=status.HTTP_200_OK)