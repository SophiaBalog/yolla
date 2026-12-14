from datetime import date
from django.db.models import Count, Q, QuerySet
from .models import DailyMenu, DeliveryRun, DeliveryZone


def get_active_menu_for_date(target_date: date | None = None) -> DailyMenu | None:
    menu_date = target_date or date.today()
    return DailyMenu.objects.filter(menu_date=menu_date, is_active=True).first()


def get_active_zones() -> QuerySet[DeliveryZone]:
    return DeliveryZone.objects.filter(is_active=True).order_by("name")


def get_delivery_runs(
    target_date: date | None = None,
    zone_id: int | None = None,
    status: str | None = None,
    courier_id: int | None = None,
) -> QuerySet[DeliveryRun]:
    run_date = target_date or date.today()

    queryset = (
        DeliveryRun.objects.filter(run_date=run_date)
        .select_related("zone", "courier")
        .annotate(
            active_orders_count=Count(
                "orders",
                filter=~Q(orders__status="cancelled"),
            )
        )
        .order_by("run_no", "cutoff_at")
    )

    if zone_id is not None:
        queryset = queryset.filter(zone_id=zone_id)
    if status:
        queryset = queryset.filter(status=status)
    if courier_id is not None:
        queryset = queryset.filter(courier_id=courier_id)

    return queryset