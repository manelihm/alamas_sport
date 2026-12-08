from django.contrib import admin
from django.utils import timezone

from .models import (
    Address,
    Favorite,
    ProductFeedback,
    ProductRequest,
)


class SuperAdminOnlyMixin:
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class AdminModerationMixin:
    """
    Admin and Super Admin can access moderation records
    according to their Django model permissions.

    Only Super Admin can delete records.
    No one can create moderation records from Django Admin.
    """

    def is_allowed_staff(self, request):
        user = request.user

        return (
            user.is_authenticated
            and user.is_staff
            and (
                user.is_superuser
                or user.role == "admin"
            )
        )

    def has_module_permission(self, request):
        if request.user.is_superuser:
            return True

        if not self.is_allowed_staff(request):
            return False

        opts = self.model._meta

        return (
            request.user.has_perm(
                f"{opts.app_label}.view_{opts.model_name}"
            )
            or request.user.has_perm(
                f"{opts.app_label}.change_{opts.model_name}"
            )
        )

    def has_view_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True

        if not self.is_allowed_staff(request):
            return False

        opts = self.model._meta

        return (
            request.user.has_perm(
                f"{opts.app_label}.view_{opts.model_name}"
            )
            or request.user.has_perm(
                f"{opts.app_label}.change_{opts.model_name}"
            )
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True

        if not self.is_allowed_staff(request):
            return False

        opts = self.model._meta

        return request.user.has_perm(
            f"{opts.app_label}.change_{opts.model_name}"
        )

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Address)
class AddressAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = (
        "city",
        "province",
        "is_default",
        "created_at",
    )

    list_filter = (
        "province",
        "is_default",
    )

    search_fields = (
        "city",
        "province",
        "user__phone_number",
    )


@admin.register(Favorite)
class FavoriteAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = (
        "product",
        "created_at",
    )

    search_fields = (
        "product__name",
        "user__phone_number",
    )


@admin.action(description="Approve selected feedback")
def approve_feedback(modeladmin, request, queryset):

    updated_count = 0

    for item in queryset:
        if item.status != ProductFeedback.Status.APPROVED:
            item.status = ProductFeedback.Status.APPROVED
            item.updated_at = timezone.now()

            item.save(
                update_fields=["status", "updated_at"]
            )

            updated_count += 1

    modeladmin.message_user(
        request,
        f"{updated_count} feedback item(s) approved.",
    )


@admin.action(description="Reject selected feedback")
def reject_feedback(modeladmin, request, queryset):

    updated_count = 0

    for item in queryset:
        if item.status != ProductFeedback.Status.REJECTED:
            item.status = ProductFeedback.Status.REJECTED
            item.updated_at = timezone.now()

            item.save(
                update_fields=["status", "updated_at"]
            )

            updated_count += 1

    modeladmin.message_user(
        request,
        f"{updated_count} feedback item(s) rejected.",
    )


@admin.action(description="Mark selected requests as in review")
def mark_requests_in_review(modeladmin, request, queryset):

    updated_count = 0

    for item in queryset:
        if item.status != ProductRequest.Status.IN_REVIEW:
            item.status = ProductRequest.Status.IN_REVIEW
            item.updated_at = timezone.now()

            item.save(
                update_fields=["status", "updated_at"]
            )

            updated_count += 1

    modeladmin.message_user(
        request,
        f"{updated_count} request(s) moved to review.",
    )


@admin.action(description="Approve selected product requests")
def approve_product_requests(modeladmin, request, queryset):

    updated_count = 0

    for item in queryset:
        if item.status != ProductRequest.Status.APPROVED:
            item.status = ProductRequest.Status.APPROVED
            item.updated_at = timezone.now()

            item.save(
                update_fields=["status", "updated_at"]
            )

            updated_count += 1

    modeladmin.message_user(
        request,
        f"{updated_count} product request(s) approved.",
    )


@admin.action(description="Reject selected product requests")
def reject_product_requests(modeladmin, request, queryset):

    updated_count = 0

    for item in queryset:
        if item.status != ProductRequest.Status.REJECTED:
            item.status = ProductRequest.Status.REJECTED
            item.updated_at = timezone.now()

            item.save(
                update_fields=["status", "updated_at"]
            )

            updated_count += 1

    modeladmin.message_user(
        request,
        f"{updated_count} product request(s) rejected.",
    )


@admin.register(ProductFeedback)
class ProductFeedbackAdmin(AdminModerationMixin, admin.ModelAdmin):

    @admin.display(description="Customer")
    def get_customer_name(self, obj):
        if not obj.user:
            return "—"

        full_name = (
            f"{obj.user.first_name} {obj.user.last_name}"
        ).strip()

        return (
            full_name
            or obj.user.username
            or f"Customer #{obj.user_id}"
        )

    @admin.display(description="Feedback")
    def get_content_preview(self, obj):
        if not obj.content:
            return "Rating only"

        if len(obj.content) > 80:
            return f"{obj.content[:80]}..."

        return obj.content

    list_display = (
        "id",
        "get_customer_name",
        "product",
        "rating",
        "get_content_preview",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "rating",
        "created_at",
    )

    search_fields = (
        "product__name",
        "content",
        "user__username",
        "user__first_name",
        "user__last_name",
    )

    ordering = (
        "-created_at",
        "-id",
    )

    list_per_page = 25

    list_select_related = (
        "user",
        "product",
    )

    readonly_fields = (
        "get_customer_name",
        "product",
        "content",
        "rating",
        "created_at",
        "updated_at",
    )

    fields = (
        "get_customer_name",
        "product",
        "content",
        "rating",
        "status",
        "created_at",
        "updated_at",
    )

    actions = (
        approve_feedback,
        reject_feedback,
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("user", "product")
        )




@admin.register(ProductRequest)
class ProductRequestAdmin(AdminModerationMixin, admin.ModelAdmin):

    @admin.display(description="Customer")
    def get_customer_name(self, obj):
        if not obj.user:
            return "—"

        full_name = (
            f"{obj.user.first_name} {obj.user.last_name}"
        ).strip()

        return (
            full_name
            or obj.user.username
            or f"Customer #{obj.user_id}"
        )

    list_display = (
        "id",
        "get_customer_name",
        "title",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "created_at",
    )

    search_fields = (
        "title",
        "description",
        "user__username",
        "user__first_name",
        "user__last_name",
    )

    ordering = (
        "-created_at",
        "-id",
    )

    list_per_page = 25

    list_select_related = (
        "user",
    )

    readonly_fields = (
        "get_customer_name",
        "title",
        "description",
        "created_at",
        "updated_at",
    )

    fields = (
        "get_customer_name",
        "title",
        "description",
        "status",
        "admin_note",
        "created_at",
        "updated_at",
    )

    actions = (
        mark_requests_in_review,
        approve_product_requests,
        reject_product_requests,
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("user")
        )
