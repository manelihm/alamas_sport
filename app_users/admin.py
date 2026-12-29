from django.contrib import admin
from django.utils import timezone
from django import forms
from .models import (
    Address,
    Favorite,
    ProductFeedback,
    ProductRequest,
    ProductRequestMessage,
    ProductRequestAttachment,
)
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from app_users.api.serializers import ProductRequestMessageSerializer
from django.utils.html import format_html, format_html_join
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
            and user.is_active
            and user.is_staff
            and (
                user.is_superuser
                or user.role in ["admin", "super_admin"]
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

class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    widget = MultipleImageInput

    def clean(self, data, initial=None):
        if not data:
            return []

        if not isinstance(data, (list, tuple)):
            data = [data]

        return [
            super(MultipleImageField, self).clean(image, initial)
            for image in data
        ]


class ProductRequestMessageInlineForm(forms.ModelForm):
    images = MultipleImageField(
        required=False,
    )

    class Meta:
        model = ProductRequestMessage
        fields = ("content", "images")

    def clean(self):
        cleaned_data = super().clean()
        content = (cleaned_data.get("content") or "").strip()
        images = cleaned_data.get("images", [])

        if not content and not images:
            raise forms.ValidationError(
                "Enter a message or attach at least one image."
            )

        if len(images) > 10:
            raise forms.ValidationError(
                "You can attach up to 10 images."
            )   

        return cleaned_data
class ProductRequestMessageInline(admin.TabularInline):
    form = ProductRequestMessageInlineForm
    model = ProductRequestMessage
    extra = 0

    fields = (
        "content",
        "images",
        "attachment_preview",
        "sender_role",
        "created_at",
        "is_read",
    )

    readonly_fields = (
        "attachment_preview",
        "sender_role",
        "created_at",
        "is_read",
    )
    ordering = ("created_at", "id")
    @admin.display(description="Attachments")
    def attachment_preview(self, obj):
        if not obj or not obj.pk:
            return "—"

        attachments = obj.attachments.all()

        if not attachments.exists():
            return "—"

        return format_html_join(
            " ",
            '<a href="{}" target="_blank">'
            '<img src="{}" style="width:90px;height:90px;'
            'object-fit:contain;border:1px solid #ccc;'
            'margin:4px;" />'
            '</a>',
            (
                (attachment.image.url, attachment.image.url)
                for attachment in attachments
            ),
        )
    def has_add_permission(self, request, obj=None):
        user = request.user

        return (
            user.is_superuser
            or (
                user.is_staff
                and getattr(user, "role", None) in ["admin", "super_admin"]
            )
        )
    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
@admin.register(ProductRequest)
class ProductRequestAdmin(AdminModerationMixin, admin.ModelAdmin):
    inlines = (ProductRequestMessageInline,)
    @admin.display(description="Customer")
    def get_customer_name(self, obj):
        if not obj.user:
            return "—"

        profile = getattr(obj.user, "profile", None)

        if profile:
            full_name = (
                f"{profile.first_name} {profile.last_name}"
            ).strip()

            if full_name:
                return full_name

        return f"Customer #{obj.user_id}"

    list_display = (
        "id",
        "get_customer_name",
        "title",
        "status",
        "assigned_to",
        "created_at",
    )

    list_filter = (
        "status",
        "created_at",
    )

    search_fields = (
        "title",
        "description",
        "messages__content",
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
        "assigned_to",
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
    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        new_message_ids = []

        for instance in instances:
            if isinstance(instance, ProductRequestMessage):
                is_new = instance.pk is None

                if is_new:
                    instance.sender = request.user

                    if (
                        request.user.is_superuser
                        or request.user.role == "super_admin"
                    ):
                        instance.sender_role = "super_admin"
                    else:
                        instance.sender_role = "admin"

                instance.save()

                if is_new:
                    new_message_ids.append(instance.pk)

        for deleted_object in formset.deleted_objects:
            deleted_object.delete()

        formset.save_m2m()

        for inline_form in formset.forms:
            if (
                inline_form.cleaned_data
                and not inline_form.cleaned_data.get("DELETE", False)
            ):
                message = inline_form.instance

                if isinstance(message, ProductRequestMessage) and message.pk:
                    for image in inline_form.cleaned_data.get("images", []):
                        ProductRequestAttachment.objects.create(
                            message=message,
                            image=image,
                        )

        channel_layer = get_channel_layer()

        if channel_layer:
            for message_id in new_message_ids:
                message = (
                    ProductRequestMessage.objects
                    .select_related("sender")
                    .prefetch_related("attachments")
                    .get(pk=message_id)
                )

                payload = ProductRequestMessageSerializer(
                    message,
                    context={"request": request},
                ).data

                async_to_sync(channel_layer.group_send)(
                    f"product_request_{message.conversation_id}",
                    {
                        "type": "chat.message",
                        "message": payload,
                    },
                )
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "assigned_to":
            kwargs["queryset"] = (
                db_field.remote_field.model.objects
                .filter(
                    is_staff=True,
                    is_active=True,
                    role__in=["admin", "super_admin"],
                )
                .select_related("profile")
                .order_by("id")
            )

        field = super().formfield_for_foreignkey(
            db_field,
            request,
            **kwargs,
        )

        if db_field.name == "assigned_to" and field:
            def label_from_instance(user):
                profile = getattr(user, "profile", None)

                if profile:
                    full_name = (
                        f"{profile.first_name} {profile.last_name}"
                    ).strip()

                    if full_name:
                        return full_name

                return f"Staff #{user.pk}"

            field.label_from_instance = label_from_instance

        return field