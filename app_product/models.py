from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.core.exceptions import ValidationError
import os
from io import BytesIO

from PIL import Image, ImageOps
from django.core.files.base import ContentFile
MAX_PRODUCT_IMAGE_SIZE = 5 * 1024 * 1024

def resize_product_image(uploaded_file):
    target_size = (1200, 1200)

    try:
        if uploaded_file.size > MAX_PRODUCT_IMAGE_SIZE:
            raise ValueError("Image size must not exceed 5 MB.")
        uploaded_file.seek(0)

        with Image.open(uploaded_file) as original:
            if original.format not in ("JPEG", "PNG", "WEBP"):
                raise ValueError("unsupported image format.")

            image = ImageOps.exif_transpose(original)
            image.load()

            if image.mode in ("RGBA", "LA") or (
                image.mode == "P" and "transparency" in image.info
            ):
                image = image.convert("RGBA")
                background = Image.new("RGBA", image.size, "white")
                background.alpha_composite(image)
                image = background.convert("RGB")
            else:
                image = image.convert("RGB")

            resampling = getattr(Image, "Resampling", Image)
            image.thumbnail(target_size, resampling.LANCZOS)

            canvas = Image.new("RGB", target_size, "white")

            x = (target_size[0] - image.width) // 2
            y = (target_size[1] - image.height) // 2

            canvas.paste(image, (x, y))

            output = BytesIO()

            canvas.save(
                output,
                format="JPEG",
                quality=88,
                optimize=True
            )

            filename = os.path.splitext(
                os.path.basename(uploaded_file.name)
            )[0] + ".jpg"

            return filename, ContentFile(output.getvalue())

    except (OSError, ValueError) as error:
        raise ValueError(
            "Invalid image format or unable to process the image."
        ) from error
class Category(models.Model):
    parent = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='subcategories'
    )
    name = models.CharField(max_length=50)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def clean(self):
        super().clean()

        if not self.parent_id:
            return

        if self.pk and self.parent_id == self.pk:
            raise ValidationError({
                "parent": "A category cannot be its own parent."
            })

        current = self.parent
        visited = set()

        while current:
            if current.pk in visited:
                raise ValidationError({
                    "parent": "Invalid category hierarchy detected."
                })

            visited.add(current.pk)

            if self.pk and current.pk == self.pk:
                raise ValidationError({
                    "parent": "A category cannot be placed under its descendant."
                })

            current = current.parent

    def __str__(self):
        if self.parent_id:
            return f"{self.parent} / {self.name}"

        return self.name

class Brand(models.Model):
    name=models.CharField(max_length=100,unique=True)
    is_active=models.BooleanField(default=True)

    def __str__(self):
        return self.name
class Sport(models.Model):
    name = models.CharField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name

        
class Product(models.Model):
    category = models.ForeignKey(
    Category,
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='products'
)
    brand = models.ForeignKey(
        Brand,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="product",
    )

    sport = models.ManyToManyField(
        Sport,
        blank=True,
        related_name="products",
    )
    name = models.CharField(max_length=50)
    description = models.TextField()
    gender = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)
    is_trending = models.BooleanField(default=False)
    trending_sort_order = models.PositiveIntegerField(default=0)
    trending_is_active = models.BooleanField(default=True)
    def __str__(self):
        return self.name
class ProductColor(models.Model):
    name = models.CharField(max_length=50)
    color_code = models.TextField()
    def __str__(self):
        return self.name

class ProductSize(models.Model):
    name = models.TextField()
    def __str__(self):
        return self.name
class ProductMaterial(models.Model):
    name = models.CharField(max_length=122)
    description = models.TextField(blank=True)
    def __str__(self):
        return self.name

class ProductOption(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="options")
    color = models.ForeignKey(ProductColor, on_delete=models.CASCADE, related_name="options")
    size = models.ForeignKey(ProductSize, on_delete=models.CASCADE, related_name="options")
    material = models.ForeignKey(ProductMaterial ,on_delete=models.CASCADE,related_name="options")
    retail_price = models.DecimalField(
        max_digits=10,
        decimal_places=0,
        validators=[MinValueValidator(0)]
)

    wholesale_price = models.DecimalField(
        max_digits=10,
        decimal_places=0,
        validators=[MinValueValidator(0)]
)

    wholesale_min_quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
)
    

    stock = models.PositiveIntegerField(default=0)
    reserved_stock = models.PositiveIntegerField(default=0)
    is_active= models.BooleanField(default=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'color', 'size', 'material'],
                name='unique_product_option',
            ),
        ]
    def __str__(self):
        return (
            f"{self.product.name} | "
            f"{self.color.name} | "
            f"{self.size.name} | "
            f"{self.material.name}"
        )

class ProductImage(models.Model):
    product = models.ForeignKey(
        ProductOption,
        on_delete=models.CASCADE,
        related_name='images'
    )
    image_url = models.ImageField(upload_to='product_images')
    is_primary = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if self.image_url and not self.image_url._committed:
            filename, processed_image = resize_product_image(
                self.image_url.file
            )

            self.image_url.save(
                filename,
                processed_image,
                save=False
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product} - Image"
@receiver(post_delete, sender=ProductImage)
def delete_product_image_file(sender, instance, **kwargs):
    """
    Delete the physical image file when its database record is deleted.
    """
    if instance.image_url:
        instance.image_url.delete(save=False)

class Discount(models.Model):
    DISCOUNT_TYPE_CHOICES = [
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed'),
    ]

    product = models.ForeignKey(ProductOption, on_delete=models.CASCADE, related_name='discounts')
    type = models.CharField(max_length=20, choices=DISCOUNT_TYPE_CHOICES)
    value = models.DecimalField(max_digits=10, decimal_places=0)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()


    def clean(self):
        super().clean()

        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValidationError({
                "end_at": "End date must be later than start date."
            })

        if self.value is not None and self.value <= 0:
            raise ValidationError({
                "value": "Discount value must be greater than zero."
            })

        if self.type == "percentage" and self.value is not None:
            if self.value > 100:
                raise ValidationError({
                    "value": "Percentage discount cannot exceed 100."
                })

        if (
            self.type == "fixed"
            and self.product_id
            and self.value is not None
            and (
                self.value > self.product.retail_price
                or self.value > self.product.wholesale_price
            )
        ):
            raise ValidationError({
                "value": "Fixed discount cannot exceed the retail or wholesale price."
            })

    def __str__(self):
        return f"{self.product} - {self.value} ({self.type})"
class DiscountCode(models.Model):
    DISCOUNT_TYPE_CHOICES = [
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed'),
    ]

    code = models.CharField(max_length=50, unique=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="assigned_discount_codes"
    )
    type = models.CharField(max_length=20, choices=DISCOUNT_TYPE_CHOICES)
    value = models.DecimalField(max_digits=10, decimal_places=0)
    is_used = models.BooleanField(default=False)
    used_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='used_discount_codes'
    )
    used_at = models.DateTimeField(null=True, blank=True)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()

    def clean(self):
        super().clean()

        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValidationError({
                "end_at": "End date must be later than start date."
            })

        if self.value is not None and self.value <= 0:
            raise ValidationError({
                "value": "Discount value must be greater than zero."
            })

        if self.type == "percentage" and self.value is not None and self.value > 100:
            raise ValidationError({
                "value": "Percentage discount cannot exceed 100."
            })

    def __str__(self):
        return self.code