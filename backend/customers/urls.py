from django.urls import path
from .views import CustomerDetailUpdateView, CustomerListCreateView

urlpatterns = [
    path("customers/", CustomerListCreateView.as_view(), name="customers-list-create"),
    path("customers/<int:customer_id>/", CustomerDetailUpdateView.as_view(), name="customer-detail-update"),
]