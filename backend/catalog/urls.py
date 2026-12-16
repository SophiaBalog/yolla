from django.urls import path
from .views import DailyMenuDetailView, DailyMenuView, DeliveryRunListView, DeliveryZoneListView

urlpatterns = [
    path("menu/", DailyMenuView.as_view(), name="daily-menu"),
    path("menu/<int:pk>/", DailyMenuDetailView.as_view(), name="daily-menu-detail"),
    path("zones/", DeliveryZoneListView.as_view(), name="delivery-zones"),
    path("runs/", DeliveryRunListView.as_view(), name="delivery-runs"),
]