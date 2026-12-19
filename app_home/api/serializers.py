from rest_framework import serializers
from app_home.models import (Banner ,HomeContent, CompanyInformation,SmallBanner, CompanyInformationContent,ContactPhone,)
from app_product.api.serializers import ProductSerializer



class BannerSerializer(serializers.ModelSerializer):

    image = serializers.ImageField(
        required=False,
        allow_null=True,
    )

    video = serializers.FileField(
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Banner
        fields = [
            "id",
            "title",
            "description",
            "image",
            "video",
            "button_link",
            "button_text",
            "sort_order",
            "is_active",
        ]

    def validate(self, attrs):
        image = attrs.get("image", serializers.empty)
        video = attrs.get("video", serializers.empty)

        # بارگذاری ویدیوی جدید: تصویر قبلی حذف شود.
        if video is not serializers.empty and video is not None:
            if image is serializers.empty:
                attrs["image"] = None

        # بارگذاری تصویر جدید: ویدیوی قبلی حذف شود.
        if image is not serializers.empty and image is not None:
            if video is serializers.empty:
                attrs["video"] = None

        current_image = attrs.get(
            "image",
            self.instance.image if self.instance else None,
        )

        current_video = attrs.get(
            "video",
            self.instance.video if self.instance else None,
        )

        if not current_image and not current_video:
            raise serializers.ValidationError(
                "You must upload an image or a video."
            )

        if current_image and current_video:
            raise serializers.ValidationError(
                "A banner cannot have both image and video."
            )

        return attrs

    def validate_video(self, value):
        if value is None:
            return value

        allowed_extensions = (".mp4", ".webm", ".mov")

        if not value.name.lower().endswith(allowed_extensions):
            raise serializers.ValidationError(
                "Only MP4, WebM and MOV video files are allowed."
            )

        return value



class  HomeContentSerializer(serializers.ModelSerializer):
    class Meta:
        model = HomeContent
        fields = ['id', 'type', 'title', 'sort_order', 'is_active', 'banner', 'discount', 'category']




class CompanyInformationContentSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyInformationContent
        fields = ['id', 'title', 'value', 'sort_order']


class CompanyInformationSerializer(serializers.ModelSerializer):
    contents = CompanyInformationContentSerializer(many=True, read_only=True)

    class Meta:
        model = CompanyInformation
        fields = ['id', 'title', 'description', 'logo_url', 'is_active', 'contents']


class CompanyInformationUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyInformation
        fields = ['title', 'description', 'logo_url']

class ContactPhoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactPhone
        fields = [
            "id",
            "title",
            "phone_number",
            "sort_order",
        ]

class SmallBannerSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(
        required=False,
        allow_null=True,
    )

    catalog_file = serializers.FileField(
        required=False,
        allow_null=True,
    )

    class Meta:
        model = SmallBanner
        fields = [
            "id",
            "title",
            "text",
            "icon",
            "image",
            "description",
            "catalog_file",
            "detail_link",
            "button_text",
            "sort_order",
            "is_active",
        ]

    def validate_catalog_file(self, value):
        if value is None:
            return value

        if not value.name.lower().endswith(".pdf"):
            raise serializers.ValidationError("Only PDF files are allowed.")

        max_size = 15 * 1024 * 1024
        if value.size > max_size:
            raise serializers.ValidationError("PDF file size must not exceed 15 MB.")

        position = value.tell()
        value.seek(0)
        header = value.read(5)
        value.seek(position)

        if header != b"%PDF-":
            raise serializers.ValidationError("The uploaded file is not a valid PDF.")

        return value