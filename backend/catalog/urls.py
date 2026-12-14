from django.urls import path
from .views import DailyMenuView

urlpatterns = [
    path("menu/", DailyMenuView.as_view(), name="daily-menu"),
]