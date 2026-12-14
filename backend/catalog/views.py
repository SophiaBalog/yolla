from django.shortcuts import render

# Create your views here.
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import DailyMenuSerializer, DeliveryRunSerializer, DeliveryZoneSerializer
from .services import get_active_menu_for_date, get_active_zones, get_delivery_runs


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