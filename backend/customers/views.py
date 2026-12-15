from django.shortcuts import render

# Create your views here.
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Customer
from .serializers import (
    CustomerSerializer,
    CustomerUpdateSerializer,
    CustomerUpsertSerializer,
)
from .services import find_or_create_customer, get_customers_queryset


class CustomerListCreateView(APIView):
    def get(self, request):
        customers = get_customers_queryset(
            search=request.query_params.get("search"),
            telegram_id=request.query_params.get("telegram_id"),
            viber_id=request.query_params.get("viber_id"),
            phone_number=request.query_params.get("phone_number"),
        )
        return Response(CustomerSerializer(customers, many=True).data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = CustomerUpsertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        customer, created = find_or_create_customer(serializer.validated_data)
        http_status = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(CustomerSerializer(customer).data, status=http_status)


class CustomerDetailUpdateView(APIView):
    def get(self, request, customer_id: int):
        customer = Customer.objects.filter(pk=customer_id).first()
        if not customer:
            return Response({"detail": "Клієнта не знайдено."}, status=status.HTTP_404_NOT_FOUND)
        return Response(CustomerSerializer(customer).data, status=status.HTTP_200_OK)

    def patch(self, request, customer_id: int):
        customer = Customer.objects.filter(pk=customer_id).first()
        if not customer:
            return Response({"detail": "Клієнта не знайдено."}, status=status.HTTP_404_NOT_FOUND)

        serializer = CustomerUpdateSerializer(customer, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(CustomerSerializer(updated).data, status=status.HTTP_200_OK)