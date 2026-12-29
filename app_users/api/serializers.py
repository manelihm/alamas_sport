from rest_framework import serializers
from app_users.models import (
    Address,
    Favorite,
    ProductFeedback,
    ProductRequest,
    ProductRequestMessage,
    ProductRequestAttachment,
)
from app_auth.models import User


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ['id', 'province', 'city', 'address', 'postal_code', 'is_default']




class FavoriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Favorite
        fields = ['id', 'product', 'created_at']


class FavoriteCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Favorite
        fields = ['id', 'product']


class ProductFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductFeedback
        fields = ['id', 'user', 'product', 'content', 'rating', 'status', 'created_at']
        read_only_fields = ['user', 'status']


class ProductFeedbackCreateSerializer(serializers.ModelSerializer):
    rating = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=5,
    )

    class Meta:
        model = ProductFeedback
        fields = ["id", "product", "content", "rating"]

    def validate(self, data):
        content = data.get("content")
        rating = data.get("rating")

        if not content and rating is None:
            raise serializers.ValidationError(
                "Provide at least a comment or a rating."
            )

        return data



class ProductRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductRequest
        fields = ['id', 'user', 'title', 'description', 'status', 'admin_note', 'created_at']
        read_only_fields = ['user', 'status', 'admin_note']


class ProductRequestCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductRequest
        fields = ['id', 'title', 'description']


class ProductRequestStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ProductRequest.Status.choices)
    admin_note = serializers.CharField(required=False, allow_blank=True)



class ProfileOverviewSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(
        source="profile.first_name",
        read_only=True,
        default="",
    )
    last_name = serializers.CharField(
        source="profile.last_name",
        read_only=True,
        default="",
    )
    gender = serializers.CharField(
        source="profile.gender",
        read_only=True,
        default="",
    )
    image = serializers.ImageField(
        source="profile.image",
        read_only=True,
        default=None,
    )
    created_at = serializers.DateTimeField(
        source="date_joined",
        read_only=True,
    )

    addresses_count = serializers.IntegerField(read_only=True)
    favorites_count = serializers.IntegerField(read_only=True)
    feedbacks_count = serializers.IntegerField(read_only=True)
    product_requests_count = serializers.IntegerField(read_only=True)
    orders_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "phone_number",
            "first_name",
            "last_name",
            "gender",
            "image",
            "created_at",
            "addresses_count",
            "favorites_count",
            "feedbacks_count",
            "product_requests_count",
            "orders_count",
        ]


class ProductRequestAttachmentSerializer(serializers.ModelSerializer):
    image = serializers.ImageField()

    class Meta:
        model = ProductRequestAttachment
        fields = ["id", "image", "created_at"]
        read_only_fields = ["id", "created_at"]


class ProductRequestMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    attachments = ProductRequestAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = ProductRequestMessage
        fields = [
            "id",
            "sender_name",
            "sender_role",
            "content",
            "attachments",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_sender_name(self, obj):
        if not obj.sender:
            return "System"

        profile = getattr(obj.sender, "profile", None)

        if profile:
            full_name = (
                f"{profile.first_name} {profile.last_name}"
            ).strip()

            if full_name:
                return full_name

        if obj.sender_role == "customer":
            return f"Customer #{obj.sender_id}"

        if obj.sender_role == "super_admin":
            return "Super Admin"

        if obj.sender_role == "admin":
            return "Admin"

        return "System"