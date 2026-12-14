from django.urls import path
from .views import DailyMenuView, DeliveryRunListView, DeliveryZoneListView

urlpatterns = [
    path("menu/", DailyMenuView.as_view(), name="daily-menu"),
    path("zones/", DeliveryZoneListView.as_view(), name="delivery-zones"),
    path("runs/", DeliveryRunListView.as_view(), name="delivery-runs"),
]