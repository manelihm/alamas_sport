from datetime import datetime, timedelta
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone

from app_payment.models import Payment
from app_order.models import Order


def shift_month(value, offset):
    month_index = value.year * 12 + value.month - 1 + offset
    year, month_index = divmod(month_index, 12)

    return value.replace(
        year=year,
        month=month_index + 1,
        day=1,
    )


def get_month_start_datetime(day, current_timezone):
    return timezone.make_aware(
        datetime(day.year, day.month, day.day),
        current_timezone,
    )


def get_sales_total(queryset):
    result = queryset.aggregate(total=Sum("amount"))
    return int(result["total"] or 0)


def admin_dashboard_context(request):

    if (
        request.path.rstrip("/") != "/admin"
        or not request.user.is_authenticated
        or not request.user.is_staff
    ):
        return {}

    user = request.user

    has_dashboard_access = (
        user.is_superuser
        or (
            user.role == "admin"
            and (
                user.has_perm("app_order.view_order")
                or user.has_perm("app_order.change_order")
            )
        )
    )

    if not has_dashboard_access:
        return {}

    today = timezone.localdate()
    current_timezone = timezone.get_current_timezone()

    tomorrow = today + timedelta(days=1)

    tomorrow_datetime = get_month_start_datetime(
        tomorrow,
        current_timezone,
    )

    successful_payments = Payment.objects.filter(
        status=Payment.Status.SUCCESS,
        paid_at__isnull=False,
    )

    # ---------------------------------
    # Weekly sales: last 7 days
    # ---------------------------------

    week_start = today - timedelta(days=6)

    week_start_datetime = get_month_start_datetime(
        week_start,
        current_timezone,
    )

    weekly_payments = successful_payments.filter(
        paid_at__gte=week_start_datetime,
        paid_at__lt=tomorrow_datetime,
    )

    weekly_total = get_sales_total(weekly_payments)

    weekly_rows = (
        weekly_payments
        .annotate(
            sale_day=TruncDate(
                "paid_at",
                tzinfo=current_timezone,
            )
        )
        .values("sale_day")
        .annotate(total=Sum("amount"))
        .order_by("sale_day")
    )

    weekly_data = {
        row["sale_day"]: int(row["total"] or 0)
        for row in weekly_rows
    }

    weekly_chart = []

    for offset in range(7):
        day = week_start + timedelta(days=offset)

        weekly_chart.append({
            "label": day.strftime("%a %d"),
            "total": weekly_data.get(day, 0),
        })

    weekly_max = max(
        (item["total"] for item in weekly_chart),
        default=0,
    )

    for item in weekly_chart:
        item["width"] = (
            round(item["total"] * 100 / weekly_max, 2)
            if weekly_max
            else 0
        )

    # ---------------------------------
    # Monthly sales: current month
    # ---------------------------------

    current_month_start = today.replace(day=1)

    current_month_datetime = get_month_start_datetime(
        current_month_start,
        current_timezone,
    )

    current_month_payments = successful_payments.filter(
        paid_at__gte=current_month_datetime,
        paid_at__lt=tomorrow_datetime,
    )

    current_month_total = get_sales_total(
        current_month_payments
    )

    # ---------------------------------
    # Monthly chart: last 12 months
    # ---------------------------------

    first_chart_month = shift_month(
        current_month_start,
        -11,
    )

    next_month = shift_month(
        current_month_start,
        1,
    )

    monthly_start_datetime = get_month_start_datetime(
        first_chart_month,
        current_timezone,
    )

    monthly_end_datetime = get_month_start_datetime(
        next_month,
        current_timezone,
    )

    monthly_payments = successful_payments.filter(
        paid_at__gte=monthly_start_datetime,
        paid_at__lt=monthly_end_datetime,
    )

    monthly_rows = (
        monthly_payments
        .annotate(
            sale_month=TruncMonth(
                "paid_at",
                tzinfo=current_timezone,
            )
        )
        .values("sale_month")
        .annotate(total=Sum("amount"))
        .order_by("sale_month")
    )

    monthly_data = {
        row["sale_month"].date().replace(day=1):
            int(row["total"] or 0)
        for row in monthly_rows
    }

    monthly_chart = []

    for offset in range(12):
        month = shift_month(
            current_month_start,
            offset - 11,
        )

        monthly_chart.append({
            "label": month.strftime("%b %Y"),
            "total": monthly_data.get(month, 0),
        })

    monthly_max = max(
        (item["total"] for item in monthly_chart),
        default=0,
    )

    for item in monthly_chart:
        item["width"] = (
            round(item["total"] * 100 / monthly_max, 2)
            if monthly_max
            else 0
        )

    # ---------------------------------
    # Current month vs previous month
    # Compare equal elapsed day periods
    # ---------------------------------

    previous_month_start = shift_month(
        current_month_start,
        -1,
    )

    previous_month_end = shift_month(
        current_month_start,
        0,
    )

    comparison_days = min(
        today.day,
        (previous_month_end - previous_month_start).days,
    )

    previous_period_end = (
        previous_month_start
        + timedelta(days=comparison_days)
    )

    previous_period_start_datetime = (
        get_month_start_datetime(
            previous_month_start,
            current_timezone,
        )
    )

    previous_period_end_datetime = (
        get_month_start_datetime(
            previous_period_end,
            current_timezone,
        )
    )

    previous_period_payments = successful_payments.filter(
        paid_at__gte=previous_period_start_datetime,
        paid_at__lt=previous_period_end_datetime,
    )

    previous_period_total = get_sales_total(
        previous_period_payments
    )

    growth_amount = (
        current_month_total - previous_period_total
    )

    growth_available = previous_period_total > 0

    growth_percent = None

    if growth_available:
        growth_percent = (
            Decimal(growth_amount)
            * Decimal("100")
            / Decimal(previous_period_total)
        ).quantize(Decimal("0.01"))

    elif current_month_total == 0:
        growth_available = True
        growth_percent = Decimal("0.00")

    comparison_max = max(
        current_month_total,
        previous_period_total,
        1,
    )

    current_month_width = round(
        current_month_total * 100 / comparison_max,
        2,
    )

    previous_month_width = round(
        previous_period_total * 100 / comparison_max,
        2,
    )

    dashboard = {
        "weekly_total": weekly_total,
        "current_month_total": current_month_total,
        "previous_period_total": previous_period_total,

        "weekly_chart": weekly_chart,
        "monthly_chart": monthly_chart,

        "growth_amount": growth_amount,
        "growth_percent": growth_percent,
        "growth_available": growth_available,
        "growth_is_positive": growth_amount >= 0,

        "current_month_width": current_month_width,
        "previous_month_width": previous_month_width,

        "comparison_days": comparison_days,

        "recent_payments": (
            successful_payments
            .select_related("order")
            .order_by("-paid_at")[:5]
        ),
    }

    return {
        "admin_dashboard": dashboard,
    }
