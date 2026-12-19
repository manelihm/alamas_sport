from django.db import models
import os
from io import BytesIO

from PIL import Image, ImageOps
from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator


def validate_pdf_file(value):
    max_size = 15 * 1024 * 1024

    if value.size > max_size:
        raise ValidationError("PDF file size must not exceed 15 MB.")

    position = value.tell()
    value.seek(0)
    header = value.read(5)
    value.seek(position)

    if header != b"%PDF-":
        raise ValidationError("The uploaded file is not a valid PDF.")
def resize_banner_image(uploaded_file):
    target_size = (1920, 1080)

    try:
        uploaded_file.seek(0)

        with Image.open(uploaded_file) as original:
            image = ImageOps.exif_transpose(original)
            image.load()

            if image.mode not in ('RGB', 'RGBA'):
                image = image.convert('RGBA')

            image.thumbnail(
                target_size,
                Image.Resampling.LANCZOS
            )

            canvas = Image.new("RGB", target_size, "black")

            x = (target_size[0] - image.width) // 2
            y = (target_size[1] - image.height) // 2

            if image.mode == "RGBA":
                canvas.paste(image, (x, y), image)
            else:
                canvas.paste(image.convert("RGB"), (x, y))

            image = canvas

            if image.mode == 'RGBA':
                background = Image.new(
                    'RGB', target_size, 'white'
                )
                background.paste(
                    image,
                    mask=image.getchannel('A')
                )
                image = background
            else:
                image = image.convert('RGB')

            output = BytesIO()

            image.save(
                output,
                format='WEBP',
                quality=85,
                method=6
            )

            filename = (
                os.path.splitext(
                    os.path.basename(uploaded_file.name)
                )[0] + '.webp'
            )

            return filename, ContentFile(output.getvalue())

    except (OSError, ValueError) as error:
        raise ValueError(
            'Invalid banner image.'
        ) from error
class Banner(models.Model):
    title = models.CharField(max_length=122)
    description = models.TextField()
    image = models.ImageField(
        upload_to='banner',
        null=True,
        blank=True,
    )

    video = models.FileField(
        upload_to='banner/videos/',
        null=True,
        blank=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=['mp4', 'webm', 'mov']
            )
        ],
    )
    button_link = models.CharField(max_length=122)
    button_text = models.CharField(max_length=122)
    sort_order = models.CharField(max_length=122)
    is_active = models.BooleanField()
    def clean(self):
        super().clean()

        if not self.image and not self.video:
            raise ValidationError(
                "You must upload an image or a video."
            )

        if self.image and self.video:
            raise ValidationError(
                "A banner cannot have both image and video."
            )
    def save(self, *args, **kwargs):
        if self.image and not self.image._committed:
            filename, processed_image = resize_banner_image(
                self.image.file
            )

            self.image.save(
                filename,
                processed_image,
                save=False
            )

        super().save(*args, **kwargs)

class HomeContent(models.Model):
    TYPE_CHOICES = [
        ('banner', 'Banner'),
        ('discount', 'Discount'),
        ('category', 'Category'),
        ('company_info', 'Company Info'),
    ]

    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    title = models.CharField(max_length=255)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    banner = models.ForeignKey(Banner, on_delete=models.SET_NULL, null=True, blank=True, related_name='home_contents')
    discount = models.ForeignKey('app_product.Discount', on_delete=models.SET_NULL, null=True, blank=True, related_name='home_contents')
    category = models.ForeignKey('app_product.Category', on_delete=models.SET_NULL, null=True, blank=True, related_name='home_contents')



class CompanyInformation(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField()
    logo_url = models.ImageField(upload_to='company/', null=True, blank=True)
    is_active = models.BooleanField(default=True)
    home_content = models.ForeignKey(HomeContent, on_delete=models.SET_NULL, null=True, blank=True, related_name='company_informations')


class CompanyInformationContent(models.Model):
    company_information = models.ForeignKey(CompanyInformation, on_delete=models.CASCADE, related_name='contents')
    title = models.CharField(max_length=255)
    value = models.TextField()
    sort_order = models.PositiveIntegerField(default=0)

class ContactPhone(models.Model):
    title = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=30)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("sort_order", "id")
        verbose_name = "Contact Phone"
        verbose_name_plural = "Contact Phones"

    def __str__(self):
        return f"{self.title} - {self.phone_number}"

class SmallBanner(models.Model):
    ICON_CHOICES = [
        ("tag", "Tag"),
        ("gift", "Gift"),
        ("megaphone", "Megaphone"),
        ("star", "Star"),
        ("book", "Catalog"),
        ("info", "Information"),
    ]

    title = models.CharField(max_length=255)
    text = models.TextField()

    image = models.ImageField(
        upload_to="small_banners/",
        null=True,
        blank=True,
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    catalog_file = models.FileField(
        upload_to="small_banners/catalogs/",
        null=True,
        blank=True,
        validators=[
            FileExtensionValidator(allowed_extensions=["pdf"]),
            validate_pdf_file,
        ],
    )
    icon = models.CharField(
        max_length=30,
        choices=ICON_CHOICES,
        default="tag",
    )

    detail_link = models.CharField(
        max_length=500,
        blank=True,
        default="",
    )

    button_text = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("sort_order", "id")
        verbose_name = "Special Announcement"
        verbose_name_plural = "Special Announcements"

    def __str__(self):
        return self.title