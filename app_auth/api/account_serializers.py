from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password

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


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        write_only=True,
    )
    new_password = serializers.CharField(
        write_only=True,
        validators=[validate_password],
    )


class RequestPhoneChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        write_only=True,
        required=False,
    )
    new_phone_number = serializers.CharField(
        max_length=20,
    )

    def validate_new_phone_number(self, value):
        value = value.strip()

        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError(
                "This phone number is already registered."
            )

        return value

    def validate(self, attrs):
        request = self.context.get("request")

        if request and request.user.role != "user":
            if not attrs.get("current_password"):
                raise serializers.ValidationError({
                    "current_password": "This field is required."
                })

        return attrs

class VerifyPhoneChangeSerializer(serializers.Serializer):
    code = serializers.CharField(
        min_length=6,
        max_length=6,
    )


class DeactivateAccountSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        write_only=True,
    )

class SendVerificationCodeSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)

    def validate_phone_number(self, value):
        value = value.strip()
        if User.objects.filter(
            phone_number=value,
            is_phone_verified=True,
        ).exists():
            raise serializers.ValidationError(
                "This phone number is already registered."
            )
        return value


class VerifyCodeSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)
    code = serializers.CharField(min_length=6, max_length=6)


class RegisterSerializer(serializers.Serializer):
    verification_token = serializers.CharField()
    username = serializers.CharField(max_length=50)
    password = serializers.CharField(min_length=8, write_only=True)
    first_name = serializers.CharField(
        max_length=50, required=False, allow_blank=True
    )
    last_name = serializers.CharField(
        max_length=50, required=False, allow_blank=True
    )


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(
        help_text="Phone number"
    )
    password = serializers.CharField(write_only=True)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class SendLoginCodeSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)

    def validate_phone_number(self, value):
        value = value.strip()
        if not User.objects.filter(
            phone_number=value,
            is_phone_verified=True,
        ).exists():
            raise serializers.ValidationError(
                "No account found with this phone number."
            )
        return value


class LoginWithCodeSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)
    code = serializers.CharField(min_length=6, max_length=6)


class RequestPasswordResetSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)

    def validate_phone_number(self, value):
        value = value.strip()
        if not User.objects.filter(
            phone_number=value,
            is_phone_verified=True,
        ).exists():
            raise serializers.ValidationError(
                "No account found with this phone number."
            )
        return value


class ResetPasswordSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)
    code = serializers.CharField(min_length=6, max_length=6)
    new_password = serializers.CharField(
        min_length=8,
        write_only=True,
    )


class UserListSerializer(serializers.ModelSerializer):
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

    class Meta:
        model = User
        fields = [
            "id",
            "phone_number",
            "first_name",
            "last_name",
            "role",
            "status",
            "date_joined",
        ]


class UserDetailSerializer(serializers.ModelSerializer):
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
            "last_login_at",
        ]


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        min_length=8,
        write_only=True,
        required=False,
    )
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
            "password",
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
        password = validated_data.pop("password", None)
        first_name = validated_data.pop("first_name", "")
        last_name = validated_data.pop("last_name", "")
        gender = validated_data.pop("gender", "")

        role = validated_data.get("role", "user")

        if role in ("admin", "super_admin") and not password:
            raise serializers.ValidationError({
                "password": "A password is required for staff accounts."
            })

        user = User.objects.create_user(
            password=password,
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


class UserUpdateSerializer(serializers.Serializer):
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
    birth_date = serializers.DateField(
        required=False,
        allow_null=True,
    )

    def update(self, instance, validated_data):
        profile, _ = UserProfile.objects.get_or_create(
            user=instance
        )

        for field, value in validated_data.items():
            setattr(profile, field, value)

        profile.save()
        return instance


class UserStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=User.STATUS_CHOICES
    )


class UserRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(
        choices=User.ROLE_CHOICES
    )