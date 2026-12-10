from django import forms
from django.contrib import admin
import nested_admin
from django.core.exceptions import ValidationError
from django.db.models import Count
from .models import (
    Brand,
    Category,
    Product,
    Sport,
    ProductColor,
    ProductSize,
    ProductMaterial,
    ProductOption,
    ProductImage,
    Discount,
    DiscountCode,
)
from django.utils.html import format_html


@admin.register(Sport)
class SportAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)
    list_editable = ("is_active",)
    ordering = ("name",)

class CategoryAdminForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = "__all__"

    def clean_name(self):
        name = self.cleaned_data.get("name", "").strip()
        parent = self.cleaned_data.get("parent")

        duplicates = Category.objects.filter(
            name__iexact=name,
            parent=parent,
        )

        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)

        if duplicates.exists():
            raise forms.ValidationError(
                "A category with this name already exists "
                "under the selected parent."
            )

        return name

    def clean_parent(self):
        parent = self.cleaned_data.get("parent")

        if not parent:
            return None

        current = parent
        visited = set()

        while current:
            if current.pk in visited:
                raise forms.ValidationError(
                    "Invalid category hierarchy detected."
                )

            visited.add(current.pk)

            if self.instance.pk and current.pk == self.instance.pk:
                raise forms.ValidationError(
                    "A category cannot be placed under its descendant."
                )

            current = current.parent

        return parent
class ProductAdminForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = "__all__"

        labels = {
            "name": "Product name",
            "description": "Product description",
            "category": "Category",
            "brand": "Brand",
            "gender": "Target gender",
            "sport": "Sport",
            "is_active": "Available on website",
            "is_trending": "Mark as trending",
            "trending_is_active": "Show in trending section",
            "trending_sort_order": "Trending display order",
        }

        help_texts = {
            "name": "Enter a clear product name.",
            "description": "Describe the product and its features.",
            "category": "Select the product category.",
            "brand": "Select the product brand.",
            "sport": "Select the sport related to this product.",
            "gender": "Enter the target gender if applicable.",
            "is_active": "Enable to show this product on the website.",
            "is_trending": "Mark this product as trending.",
            "trending_is_active": "Show or hide it in the trending section.",
            "trending_sort_order": "Smaller numbers appear first.",
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        brand_queryset = Brand.objects.filter(is_active=True)

        if self.instance.pk and self.instance.brand_id:
            brand_queryset = (
                brand_queryset |
                Brand.objects.filter(pk=self.instance.brand_id)
            )

        self.fields["brand"].queryset = brand_queryset


        category_queryset = Category.objects.filter(
            is_active=True
        )

        if self.instance.pk and self.instance.category_id:
            category_queryset = (
                category_queryset
                | Category.objects.filter(
                    pk=self.instance.category_id
                )
            )

        self.fields["category"].queryset = category_queryset

        sport_queryset = Sport.objects.filter(is_active=True)

        if self.instance.pk:
            sport_queryset = sport_queryset | self.instance.sport.all()

        self.fields["sport"].queryset = sport_queryset.distinct()
    def clean_brand(self):
        brand = self.cleaned_data.get("brand")

        if not brand:
            if self.instance.pk:
                return None

            raise forms.ValidationError(
                "Please select a brand for this product."
            )

        if not brand.is_active:
            if not (
                self.instance.pk
                and self.instance.brand_id == brand.pk
            ):
                raise forms.ValidationError(
                    "Please select an active brand."
                )

        return brand


    def clean_category(self):
        category = self.cleaned_data.get("category")

        if not category:
            return None

        if not category.is_active:
            if not (
                self.instance.pk
                and self.instance.category_id == category.pk
            ):
                raise forms.ValidationError(
                    "Please select an active category."
                )

        return category
@admin.action(description="Activate selected categories")
def activate_categories(modeladmin, request, queryset):

    updated_count = 0

    for category in queryset:
        if not category.is_active:
            category.is_active = True
            category.save(update_fields=["is_active"])
            updated_count += 1

    modeladmin.message_user(
        request,
        f"{updated_count} category(s) activated.",
    )


@admin.action(description="Deactivate selected categories")
def deactivate_categories(modeladmin, request, queryset):

    updated_count = 0

    for category in queryset:
        if category.is_active:
            category.is_active = False
            category.save(update_fields=["is_active"])
            updated_count += 1

    modeladmin.message_user(
        request,
        f"{updated_count} category(s) deactivated.",
    )

class ProductImageInline(nested_admin.NestedTabularInline):
    model = ProductImage
    extra = 1
    fields = (
        "image_url",
        "image_preview",
        "is_primary",
    )
    readonly_fields = ("image_preview",)

    @admin.display(description="Image Preview")
    def image_preview(self, obj):
        if not obj or not obj.image_url:
            return "No image"

        return format_html(
            '<img src="{}" '
            'style="max-width:120px; max-height:120px; '
            'object-fit:contain;" />',
            obj.image_url.url,
        )

class DiscountInline(nested_admin.NestedTabularInline):
    model = Discount
    extra = 0
    fields = ("type", "value", "start_at", "end_at")


class ProductOptionInline(nested_admin.NestedStackedInline):
    model = ProductOption
    extra = 1
    readonly_fields = ("reserved_stock",)
    autocomplete_fields = ("color", "size", "material")

    fields = (
        ("color", "size", "material"),
        ("retail_price", "wholesale_price"),
        "wholesale_min_quantity",
        ("stock", "reserved_stock", "is_active"),
    )
    inlines = (
        ProductImageInline,
        DiscountInline,
    )




@admin.register(Product)
class ProductAdmin(nested_admin.NestedModelAdmin):
    @admin.display(description="Sports")
    def sport_list(self, obj):
        return ", ".join(
            obj.sport.values_list("name", flat=True)
        )
    form = ProductAdminForm
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.prefetch_related("sport")
    autocomplete_fields = ("category", "brand", "sport")
    list_display = (
        "id",
        "name",
        "category",
        "brand",
        "sport_list",
        "gender",
        "is_active",
        "is_trending",
        "trending_is_active",
    )

    list_filter = (
        "category",
        "brand",
        "sport",
        "gender",
        "is_active",
        "is_trending",
        "trending_is_active",
    )

    search_fields = (
        "name",
        "brand__name",
        "description",
    )

    ordering = ("-id",)
    list_per_page = 25
    list_select_related = ("category","brand")
    save_on_top = True

    fieldsets = (
    (
        "1. Product Information",
        {
            "description": "Basic information about the product.",
            "fields": (
                "name",
                "description",
                "category",
                "brand",
                "sport",
                "gender",
            ),
        },
    ),
    (
        "2. Product Availability",
        {
            "description": "Control whether the product is available on the website.",
            "fields": ("is_active",),
        },
    ),
    (
        "3. Trending Settings",
        {
            "classes": ("collapse",),
            "description": "Optional settings for trending products.",
            "fields": (
                "is_trending",
                "trending_is_active",
                "trending_sort_order",
            ),
        },
    ),
)

    inlines = (ProductOptionInline,)
class BrandProductInline(admin.TabularInline):
    model = Product
    extra = 0
    can_delete = False
    show_change_link = True

    fields = (
        "name",
        "category",
        "gender",
        "is_active",
    )

    readonly_fields = (
        "name",
        "category",
        "gender",
        "is_active",
    )
    @admin.display(description="Brand")
    def product_brand(self, obj):
        return obj.brand.name if obj.brand else "—"

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    form = CategoryAdminForm

    list_display = (
        "id",
        "name",
        "parent",
        "get_product_count",
        "get_subcategory_count",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "name",
        "description",
        "parent__name",
    )

    ordering = (
        "parent__name",
        "name",
    )

    list_select_related = ("parent",)
    list_per_page = 25

    actions = (
        activate_categories,
        deactivate_categories,
    )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        return queryset.annotate(
            _product_count=Count(
                "products",
                distinct=True,
            ),
            _subcategory_count=Count(
                "subcategories",
                distinct=True,
            ),
        )

    @admin.display(
        description="Products",
        ordering="_product_count",
    )
    def get_product_count(self, obj):
        return obj._product_count

    @admin.display(
        description="Subcategories",
        ordering="_subcategory_count",
    )
    def get_subcategory_count(self, obj):
        return obj._subcategory_count

    def has_delete_permission(self, request, obj=None):
        if not request.user.is_superuser:
            return False

        if obj is None:
            return True

        return (
            not obj.products.exists()
            and not obj.subcategories.exists()
        )

    def get_actions(self, request):
        actions = super().get_actions(request)

        # Disable bulk deletion of categories.
        actions.pop("delete_selected", None)

        return actions

    def delete_model(self, request, obj):
        if (
            obj.products.exists()
            or obj.subcategories.exists()
        ):
            raise ValidationError(
                "This category cannot be deleted while "
                "it has products or subcategories."
            )

        super().delete_model(request, obj)
@admin.register(ProductColor)
class ProductColorAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "color_code")
    search_fields = ("name", "color_code")
    ordering = ("name",)


@admin.register(ProductSize)
class ProductSizeAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(ProductMaterial)
class ProductMaterialAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name", "description")
    ordering = ("name",)


@admin.register(ProductOption)
class ProductOptionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "product",
        "color",
        "size",
        "material",
        "retail_price",
        "wholesale_price",
        "wholesale_min_quantity",
        "stock",
        "reserved_stock",
        "is_active",
    )

    list_filter = (
        "product__category",
        "product__brand",
        "color",
        "size",
        "material",
        "is_active",
    )

    search_fields = (
        "product__name",
        "color__name",
        "size__name",
        "material__name",
    )

    readonly_fields = ("reserved_stock",)
    list_select_related = (
        "product",
        "color",
        "size",
        "material",
    )
    ordering = ("-id",)
    list_per_page = 25

@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "get_product_variant",
        "image_preview",
        "is_primary",
    )

    list_filter = (
        "is_primary",
        "product__product__category",
        "product__product__brand",
    )

    search_fields = (
        "product__product__name",
        "product__color__name",
        "product__size__name",
    )

    list_select_related = (
        "product",
        "product__product",
        "product__color",
        "product__size",
    )

    readonly_fields = ("image_preview",)

    ordering = ("-id",)
    list_per_page = 25

    @admin.display(description="Product Variant")
    def get_product_variant(self, obj):
        return str(obj.product)

    @admin.display(description="Image Preview")
    def image_preview(self, obj):
        if not obj or not obj.image_url:
            return "No image"

        return format_html(
            '<img src="{}" '
            'style="max-width:120px; max-height:120px; '
            'object-fit:contain;" />',
            obj.image_url.url,
        )


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "get_product_variant",
        "type",
        "value",
        "start_at",
        "end_at",
    )

    list_filter = (
        "type",
        "start_at",
        "end_at",
    )

    search_fields = (
        "product__product__name",
        "product__color__name",
        "product__size__name",
    )

    list_select_related = (
        "product",
        "product__product",
    )

    ordering = ("-start_at",)
    list_per_page = 25

    @admin.display(description="Product Variant")
    def get_product_variant(self, obj):
        return str(obj.product)


@admin.register(DiscountCode)
class DiscountCodeAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "code",
        "assigned_to",
        "type",
        "value",
        "is_used",
        "used_by",
        "start_at",
        "end_at",
    )

    list_filter = (
        "type",
        "is_used",
        "start_at",
        "end_at",
    )

    search_fields = (
        "code",
        "assigned_to__username",
        "used_by__username",
    )

    readonly_fields = (
        "is_used",
        "used_by",
        "used_at",
    )

    ordering = ("-id",)
    list_per_page = 25


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "get_product_count", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)
    ordering = ("name",)
    @admin.display(description="Products")
    def get_product_count(self, obj):
        return obj.product.count()
    inlines = (BrandProductInline,)