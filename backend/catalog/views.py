from django.db import IntegrityError
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import DailyMenuSerializer, DeliveryRunSerializer, DeliveryZoneSerializer
from .services import get_active_menu_for_date, get_active_zones, get_delivery_runs,resolve_target_menu_date
from .models import DailyMenu, DeliveryRun


class DailyMenuView(APIView):
    def get(self, request):
        raw_date = request.query_params.get("date")
        target_date = None

        if raw_date:
            target_date = parse_date(raw_date)
            if not target_date:
                return Response(
                    {"detail": "Некоректний формат дати. Очікується YYYY-MM-DD."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        menu = get_active_menu_for_date(target_date=target_date)
        if not menu:
            return Response(
                {"detail": "Активне меню на вказану дату не знайдено."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(DailyMenuSerializer(menu).data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = DailyMenuSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            serializer.save()
        except IntegrityError:
            return Response(
                {"detail": "Меню на цю дату вже існує."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class DailyMenuDetailView(APIView):
    def patch(self, request, pk):
        menu = DailyMenu.objects.filter(pk=pk).first()
        if not menu:
            return Response(
                {"detail": "Денне меню не знайдено."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = DailyMenuSerializer(menu, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class DeliveryZoneListView(APIView):
    def get(self, request):
        zones = get_active_zones()
        return Response(DeliveryZoneSerializer(zones, many=True).data, status=status.HTTP_200_OK)


class DeliveryRunListView(APIView):
    def get(self, request):
        raw_date = request.query_params.get("date")
        target_date = None

        if raw_date:
            target_date = parse_date(raw_date)
            if not target_date:
                return Response(
                    {"detail": "Некоректний формат дати. Очікується YYYY-MM-DD."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        zone_id = request.query_params.get("zone_id")
        courier_id = request.query_params.get("courier_id")
        run_status = request.query_params.get("status")

        if zone_id and not zone_id.isdigit():
            return Response({"detail": "zone_id має бути числом."}, status=status.HTTP_400_BAD_REQUEST)
        if courier_id and not courier_id.isdigit():
            return Response({"detail": "courier_id має бути числом."}, status=status.HTTP_400_BAD_REQUEST)

        runs = get_delivery_runs(
            target_date=target_date,
            zone_id=int(zone_id) if zone_id else None,
            status=run_status,
            courier_id=int(courier_id) if courier_id else None,
        )
        return Response(DeliveryRunSerializer(runs, many=True).data, status=status.HTTP_200_OK)



class ActiveMenuView(APIView):
    def get(self, request):
        raw_date = request.query_params.get("date")
        requested_date = None
        if raw_date:
            requested_date = parse_date(raw_date)
            if not requested_date:
                return Response(
                    {"detail": "Некоректний формат дати. Використовуйте YYYY-MM-DD."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        target_date, is_tomorrow = resolve_target_menu_date(requested_date)
        menu = DailyMenu.objects.filter(menu_date=target_date, is_active=True).first()
        if not menu:
            return Response(
                {"detail": f"Активне меню на {target_date.isoformat()} не знайдено."},
                status=status.HTTP_404_NOT_FOUND,
            )

        runs = (
            DeliveryRun.objects.filter(run_date=target_date, status=DeliveryRun.Status.OPEN)
            .select_related("zone", "courier")
            .order_by("zone__name", "run_no")
        )

        data = DailyMenuSerializer(menu).data
        data["is_tomorrow"] = is_tomorrow
        data["available_runs"] = DeliveryRunSerializer(runs, many=True).data
        return Response(data, status=status.HTTP_200_OK)