from django.urls import path
from .views import (
    KitchenFinanceReportView,
    OrderDetailUpdateView,
    OrderListCreateView,
    RunOrdersView,
    UnrecognizedMessageListCreateView,
    UnrecognizedMessageUpdateView,
)

urlpatterns = [
    path("orders/", OrderListCreateView.as_view(), name="orders-list-create"),
    path("orders/<int:order_id>/", OrderDetailUpdateView.as_view(), name="order-detail-update"),
    path("courier/runs/<int:run_id>/orders/", RunOrdersView.as_view(), name="courier-run-orders"),
    path(
        "bot/unrecognized-messages/",
        UnrecognizedMessageListCreateView.as_view(),
        name="unrecognized-messages",
    ),
    path(
        "bot/unrecognized-messages/<int:message_id>/",
        UnrecognizedMessageUpdateView.as_view(),
        name="unrecognized-message-detail",
    ),
    path("reports/kitchen-finance/", KitchenFinanceReportView.as_view(), name="kitchen-finance-report"),
]