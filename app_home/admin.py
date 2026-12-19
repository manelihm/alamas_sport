from django import forms
from django.contrib import admin
from django.utils.html import format_html
from app_home.models import (
    Banner,
    CompanyInformation,
    CompanyInformationContent,
    HomeContent,
    ContactPhone,
    SmallBanner,
)


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "image_preview",
        "sort_order",
        "is_active",
    )

    list_editable = ("sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("title", "description")
    ordering = ("id",)
    readonly_fields = ("image_preview",)

    fieldsets = (
        ("Banner Information", {
            "fields": (
                "title",
                "description",
                "image",
                "image_preview",
                "video"
            )
        }),
        ("Button Settings", {
            "fields": (
                "button_text",
                "button_link",
            )
        }),
        ("Display Settings", {
            "fields": (
                "sort_order",
                "is_active",
            )
        }),
    )

    @admin.display(description="Image Preview")
    def image_preview(self, obj):
        if not obj or not obj.image:
            return "No image"

        return format_html(
            '<img src="{}" '
            'style="max-width:240px; max-height:120px; '
            'object-fit:contain;" />',
            obj.image.url,
        )
class CompanyInformationContentInline(admin.TabularInline):
    model = CompanyInformationContent
    extra = 1
    fields = ("title", "value", "sort_order")
    ordering = ("sort_order",)


@admin.register(CompanyInformation)
class CompanyInformationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "is_active",
    )

    list_filter = ("is_active",)
    search_fields = ("title", "description")
    readonly_fields = ("logo_preview",)

    fieldsets = (
        ("Company Information", {
            "fields": (
                "title",
                "description",
                "logo_url",
                "logo_preview",
                "is_active",
            )
        }),
    )

    inlines = (CompanyInformationContentInline,)

    @admin.display(description="Logo Preview")
    def logo_preview(self, obj):
        if not obj or not obj.logo_url:
            return "No logo"

        return format_html(
            '<img src="{}" '
            'style="max-width:180px; max-height:100px; '
            'object-fit:contain;" />',
            obj.logo_url.url,
        )

class HomeContentAdminForm(forms.ModelForm):

    class Meta:
        model = HomeContent
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()

        content_type = cleaned_data.get("type")

        selected_field = {
            "banner": "banner",
            "discount": "discount",
            "category": "category",
        }.get(content_type)

        if selected_field and not cleaned_data.get(selected_field):
            self.add_error(
                selected_field,
                "Select an item for the chosen content type."
            )

        for field_name in ("banner", "discount", "category"):
            if field_name != selected_field:
                cleaned_data[field_name] = None

        return cleaned_data


@admin.register(HomeContent)
class HomeContentAdmin(admin.ModelAdmin):
    form = HomeContentAdminForm

    list_display = (
        "id",
        "type",
        "title",
        "sort_order",
        "is_active",
    )
    list_editable = ("sort_order", "is_active")
    list_filter = ("type", "is_active")
    search_fields = ("title",)
    ordering = ("sort_order",)

    fieldsets = (
        ("Section Information", {
            "fields": (
                "type",
                "title",
            )
        }),
        ("Related Content", {
            "fields": (
                "banner",
                "discount",
                "category",
            )
        }),
        ("Display Settings", {
            "fields": (
                "sort_order",
                "is_active",
            )
        }),
    )

@admin.register(ContactPhone)
class ContactPhoneAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "phone_number",
        "sort_order",
        "is_active",
    )

    list_editable = (
        "sort_order",
        "is_active",
    )

    list_filter = ("is_active",)

    search_fields = (
        "title",
        "phone_number",
    )

    ordering = ("sort_order", "id")

    fieldsets = (
        ("Contact Information", {
            "fields": (
                "title",
                "phone_number",
            )
        }),
        ("Display Settings", {
            "fields": (
                "sort_order",
                "is_active",
            )
        }),
    )

@admin.register(SmallBanner)
class SmallBannerAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "icon",
        "image_preview",
        "catalog_preview",
        "sort_order",
        "is_active",
    )

    list_editable = (
        "sort_order",
        "is_active",
    )

    list_filter = (
        "is_active",
        "icon",
    )

    search_fields = (
        "title",
        "text",
        "description",
    )

    ordering = ("sort_order", "id")

    readonly_fields = (
        "image_preview",
        "catalog_preview",
    )

    fieldsets = (
        ("Announcement Bar", {
            "fields": (
                "title",
                "text",
                "icon",
            )
        }),
        ("Popup Content", {
            "fields": (
                "image",
                "image_preview",
                "description",
                "catalog_file",
                "catalog_preview",
            )
        }),
        ("Optional Button", {
            "fields": (
                "button_text",
                "detail_link",
            )
        }),
        ("Display Settings", {
            "fields": (
                "sort_order",
                "is_active",
            )
        }),
    )

    @admin.display(description="Image Preview")
    def image_preview(self, obj):
        if not obj or not obj.image:
            return "No image"

        return format_html(
            '<img src="{}" '
            'style="max-width:240px; max-height:120px; '
            'object-fit:contain;" />',
            obj.image.url,
        )

    @admin.display(description="Catalog PDF")
    def catalog_preview(self, obj):
        if not obj or not obj.catalog_file:
            return "No catalog"

        return format_html(
            '<a href="{}" target="_blank">View PDF</a>',
            obj.catalog_file.url,
        )