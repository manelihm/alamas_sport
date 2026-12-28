
from rest_framework import serializers

from app_auth.models import User, UserProfile


class MyAccountSerializer(serializers.ModelSerializer):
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
    birth_date = serializers.DateField(
        source="profile.birth_date",
        read_only=True,
        default=None,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "phone_number",
            "first_name",
            "last_name",
            "gender",
            "image",
            "birth_date",
            "role",
            "status",
            "is_phone_verified",
            "date_joined",
        ]


class MyAccountUpdateSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(
        source="profile.first_name",
        max_length=50,
        required=False,
        allow_blank=True,
    )
    last_name = serializers.CharField(
        source="profile.last_name",
        max_length=50,
        required=False,
        allow_blank=True,
    )
    gender = serializers.ChoiceField(
        source="profile.gender",
        choices=UserProfile.GENDER_CHOICES,
        required=False,
        allow_blank=True,
    )
    image = serializers.ImageField(
        source="profile.image",
        required=False,
        allow_null=True,
    )
    birth_date = serializers.DateField(
        source="profile.birth_date",
        required=False,
        allow_null=True,
    )

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "gender",
            "image",
            "birth_date",
        ]

    def update(self, instance, validated_data):
        profile_data = validated_data.pop("profile", {})

        profile, _ = UserProfile.objects.get_or_create(
            user=instance
        )

        for field, value in profile_data.items():
            setattr(profile, field, value)

        profile.save()
        return instance


class RequestPhoneChangeSerializer(serializers.Serializer):
    new_phone_number = serializers.CharField(max_length=20)

    def validate_new_phone_number(self, value):
        value = value.strip()

        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError(
                "This phone number is already registered."
            )

        return value


class VerifyPhoneChangeSerializer(serializers.Serializer):
    code = serializers.CharField(
        min_length=6,
        max_length=6,
    )


class RequestAccountDeactivationSerializer(serializers.Serializer):
    pass


class VerifyAccountDeactivationSerializer(serializers.Serializer):
    code = serializers.CharField(
        min_length=6,
        max_length=6,
    )
    confirmation = serializers.BooleanField()


class UserCreateSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(
        max_length=50,
        required=False,
        allow_blank=True,
    )
    last_name = serializers.CharField(
        max_length=50,
        required=False,
        allow_blank=True,
    )
    gender = serializers.ChoiceField(
        choices=UserProfile.GENDER_CHOICES,
        required=False,
        allow_blank=True,
    )

    class Meta:
        model = User
        fields = [
            "phone_number",
            "first_name",
            "last_name",
            "gender",
            "role",
        ]

    def validate_phone_number(self, value):
        value = value.strip()

        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError(
                "This phone number is already registered."
            )

        return value

    def create(self, validated_data):
        first_name = validated_data.pop("first_name", "")
        last_name = validated_data.pop("last_name", "")
        gender = validated_data.pop("gender", "")

        user = User.objects.create_user(
            password=None,
            is_phone_verified=True,
            **validated_data,
        )

        UserProfile.objects.create(
            user=user,
            first_name=first_name,
            last_name=last_name,
            gender=gender,
        )

        return user
