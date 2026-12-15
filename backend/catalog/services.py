from django.db.models import Count, Q, QuerySet
from .models import DailyMenu, DeliveryRun, DeliveryZone
from datetime import date, time, timedelta
from django.utils import timezone

NEXT_DAY_SWITCH_TIME = time(17, 0) 


def get_active_menu_for_date(target_date: date | None = None) -> DailyMenu | None:
    menu_date = target_date or timezone.localdate()
    return DailyMenu.objects.filter(menu_date=menu_date, is_active=True).first()


def get_active_zones() -> QuerySet[DeliveryZone]:
    return DeliveryZone.objects.filter(is_active=True).order_by("name")


def get_delivery_runs(
    target_date: date | None = None,
    zone_id: int | None = None,
    status: str | None = None,
    courier_id: int | None = None,
) -> QuerySet[DeliveryRun]:
    run_date = target_date or timezone.localdate()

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



def resolve_target_menu_date(requested_date: date | None = None) -> tuple[date, bool]:
    """
    Визначає актуальну дату меню/замовлення.
    Повертає (target_date, switched_to_tomorrow).
    """
    if requested_date is not None:
        return requested_date, False

    now_local = timezone.localtime()
    today = now_local.date()

    if now_local.time() >= NEXT_DAY_SWITCH_TIME:
        return today + timedelta(days=1), True

    today_menu_active = DailyMenu.objects.filter(menu_date=today, is_active=True).exists()
    has_open_runs_today = DeliveryRun.objects.filter(
        run_date=today,
        status=DeliveryRun.Status.OPEN,
        cutoff_at__gt=timezone.now(),
    ).exists()

    if not today_menu_active or not has_open_runs_today:
        tomorrow = today + timedelta(days=1)
        if DailyMenu.objects.filter(menu_date=tomorrow, is_active=True).exists():
            return tomorrow, True

    return today, False