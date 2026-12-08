import json
from datetime import timedelta

from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from .models import AdminVisitSession, AuditEvent


class SuperAdminReadOnlyMixin:

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AdminVisitSession)
class AdminVisitSessionAdmin(
    SuperAdminReadOnlyMixin,
    admin.ModelAdmin,
):

    list_display = (
        "get_admin_name",
        "started_at",
        "last_activity_at",
        "get_duration",
        "get_status",
    )

    list_filter = (
        "started_at",
        "ended_at",
    )

    search_fields = (
        "user__username",
        "user__first_name",
        "user__last_name",
    )

    ordering = ("-started_at",)

    date_hierarchy = "started_at"

    @admin.display(description="Admin")
    def get_admin_name(self, obj):
        full_name = (
            f"{obj.user.first_name} {obj.user.last_name}"
        ).strip()

        return (
            full_name
            or obj.user.username
            or f"Admin #{obj.user_id}"
        )

    @admin.display(description="Duration")
    def get_duration(self, obj):

        end_time = obj.ended_at

        if end_time is None:
            if (
                timezone.now() - obj.last_activity_at
                <= timedelta(minutes=30)
            ):
                end_time = timezone.now()
            else:
                end_time = obj.last_activity_at

        duration = end_time - obj.started_at

        total_seconds = max(
            0,
            int(duration.total_seconds()),
        )

        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        return f"{hours}h {minutes}m {seconds}s"

    @admin.display(description="Status")
    def get_status(self, obj):

        if obj.ended_at is not None:
            return "Finished"

        if (
            timezone.now() - obj.last_activity_at
            <= timedelta(minutes=30)
        ):
            return "Active"

        return "Inactive"

    def get_fields(self, request, obj=None):
        return (
            "user",
            "session_key",
            "started_at",
            "last_activity_at",
            "ended_at",
        )


@admin.register(AuditEvent)
class AuditEventAdmin(
    SuperAdminReadOnlyMixin,
    admin.ModelAdmin,
):

    list_display = (
        "created_at",
        "actor",
        "action",
        "model_label",
        "object_repr",
        "http_method",
    )

    list_filter = (
        "action",
        "model_label",
        "created_at",
    )

    search_fields = (
        "actor__username",
        "actor__first_name",
        "actor__last_name",
        "object_repr",
        "model_label",
        "request_path",
    )

    ordering = ("-created_at",)

    date_hierarchy = "created_at"

    list_per_page = 50

    readonly_fields = (
        "changes_pretty",
        "details_pretty",
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("actor")
        )

    def get_fields(self, request, obj=None):
        return (
            "actor",
            "action",
            "model_label",
            "object_pk",
            "object_repr",
            "request_path",
            "http_method",
            "created_at",
            "changes_pretty",
            "details_pretty",
        )

    @admin.display(description="Changes")
    def changes_pretty(self, obj):
        content = json.dumps(
            obj.changes,
            ensure_ascii=False,
            indent=2,
        )

        return format_html(
            "<pre style='white-space:pre-wrap'>{}</pre>",
            content,
        )

    @admin.display(description="Details")
    def details_pretty(self, obj):
        content = json.dumps(
            obj.details,
            ensure_ascii=False,
            indent=2,
        )

        return format_html(
            "<pre style='white-space:pre-wrap'>{}</pre>",
            content,
        )
