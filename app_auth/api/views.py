from rest_framework.decorators import api_view, permission_classes
from drf_yasg import openapi
from django.db import transaction
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from datetime import timedelta
from drf_yasg.utils import swagger_auto_schema
from django.db import models
from app_auth.models import User, UserProfile, PhoneVerification
from app_auth.api.serializers import SendVerificationCodeSerializer
from app_auth.utils import (
    generate_verification_code,
    send_sms,
    hash_code,
    revoke_user_refresh_tokens,
)
from django.conf import settings
from django.core import signing
from app_auth.api.account_serializers import UserCreateSerializer
from app_auth.api.serializers import VerifyCodeSerializer , RegisterSerializer , LoginSerializer ,SendLoginCodeSerializer, LoginWithCodeSerializer ,RequestPasswordResetSerializer, ResetPasswordSerializer ,UserListSerializer, UserDetailSerializer,UserUpdateSerializer, UserStatusSerializer, UserRoleSerializer
from django.shortcuts import get_object_or_404
from app_auth.utils import verify_code as check_code
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken as RefreshTokenObj
from rest_framework_simplejwt.exceptions import TokenError
from app_auth.api.serializers import LogoutSerializer
from rest_framework.permissions import BasePermission
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

class IsSuperUser(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)




@swagger_auto_schema(
    method="post",
    operation_summary="Register Customer",
    operation_description=(
        "Receives a phone number, generates a verification code, "
        "and sends it to the customer."
    ),
    request_body=RegisterSerializer,
)
@api_view(["POST"])
def send_verification_code(request):
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    phone_number = serializer.validated_data["phone_number"]

    PhoneVerification.objects.filter(
        phone=phone_number,
        purpose="register",
    ).delete()

    code = generate_verification_code()

    PhoneVerification.objects.create(
        phone=phone_number,
        code_hash=hash_code(code),
        purpose="register",
        expires_at=timezone.now() + timedelta(minutes=2),
    )

    send_sms(phone_number, code)

    response_data = {
        "message": "Verification code sent successfully.",
    }

    if getattr(settings, "OTP_RETURN_CODE", False):
        response_data["verification_code"] = code

    return Response(response_data, status=status.HTTP_200_OK)
@swagger_auto_schema(
    method="post",
    operation_summary="Verify Registration Code and Login",
    operation_description=(
        "Verifies the customer's phone number, creates the account, "
        "and returns authentication tokens."
    ),
    request_body=VerifyCodeSerializer,
)
@api_view(["POST"])
def verify_registration_code(request):
    serializer = VerifyCodeSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    phone_number = serializer.validated_data["phone_number"]
    code = serializer.validated_data["code"]

    if User.objects.filter(phone_number=phone_number).exists():
        return Response(
            {"error": "This phone number is already registered."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    verification = PhoneVerification.objects.filter(
        phone=phone_number,
        purpose="register",
    ).order_by("-created_at").first()

    if not verification:
        return Response(
            {"error": "No verification code found for this phone number."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if verification.expires_at <= timezone.now():
        verification.delete()
        return Response(
            {"error": "This code has expired. Please request a new one."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if verification.attempt_count >= 5:
        verification.delete()
        return Response(
            {"error": "Too many failed attempts. Please request a new code."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not check_code(code, verification.code_hash):
        verification.attempt_count += 1
        verification.save(update_fields=["attempt_count"])

        return Response(
            {"error": "Incorrect code."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        user = User.objects.create_user(
            phone_number=phone_number,
            password=None,
            is_phone_verified=True,
            role="user",
        )

        UserProfile.objects.create(user=user)

        user.last_login_at = timezone.now()
        user.save(update_fields=["last_login_at"])

        verification.delete()

        refresh = RefreshToken.for_user(user)

    return Response(
        {
            "message": "Registration and login successful.",
            "data": {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
        },
        status=status.HTTP_200_OK,
    )

@swagger_auto_schema(
    method='post',
    operation_summary="Register",
    operation_description=(
        "Completes registration using the verification token "
        "received after verifying the phone number. "
        "No username or password is required."
    ),
    request_body=RegisterSerializer,
    responses={
        201: "Account created successfully",
        400: "Invalid data or expired token",
    }
)
@api_view(['POST'])
def register(request):
    serializer = RegisterSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    token = serializer.validated_data["verification_token"]

    try:
        data = signing.loads(token, max_age=600)
    except signing.SignatureExpired:
        return Response(
            {
                "error": (
                    "Verification token has expired. "
                    "Please verify your phone number again."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    except signing.BadSignature:
        return Response(
            {"error": "Invalid or tampered verification token."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    
       

    if data.get("purpose") != "register":
        return Response(
            {"error": "Invalid token purpose."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    phone_number = data.get("phone_number")

    if not phone_number:
        return Response(
            {"error": "Invalid verification token."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if User.objects.filter(
        phone_number=phone_number,
        is_phone_verified=True,
    ).exists():
        return Response(
            {"error": "This phone number is already registered."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        user = User.objects.create_user(
            phone_number=phone_number,
            password=None,
            is_phone_verified=True,
        )

        UserProfile.objects.create(user=user)

    return Response(
        {"message": "Account created successfully."},
        status=status.HTTP_201_CREATED,
    )

@swagger_auto_schema(
    method='post',
    operation_summary="Admin Login",
    request_body=LoginSerializer,
)
@api_view(['POST'])
def login(request):
    serializer = LoginSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    phone_number = serializer.validated_data["identifier"].strip()
    password = serializer.validated_data["password"]

    user = User.objects.filter(
        phone_number=phone_number
    ).first()

    if user is None:
        return Response(
            {"error": "Invalid phone number or password."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if user.role not in ["admin", "super_admin"]:
        return Response(
            {"error": "Please use phone verification to log in."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if not user.check_password(password):
        return Response(
            {"error": "Invalid phone number or password."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not user.is_active or user.status != "active":
        return Response(
            {"error": "This account is inactive or blocked."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user.last_login_at = timezone.now()
    user.save(update_fields=["last_login_at"])

    refresh = RefreshToken.for_user(user)

    return Response({
        "data": {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        },
        "message": "Logged in successfully.",
    })


@swagger_auto_schema(
    method='post',
    operation_summary="Logout",
    operation_description="Logs out the current user by blacklisting their refresh token, so it can no longer be used to get new access tokens. Only accessible by logged-in users.",
    request_body=LogoutSerializer,
    responses={200: "Logged out successfully", 400: "Invalid or already blacklisted token"}
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    serializer = LogoutSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        token = RefreshTokenObj(serializer.validated_data['refresh'])
        token.blacklist()
    except TokenError:
        return Response({"error": "Invalid or already blacklisted token."}, status=status.HTTP_400_BAD_REQUEST)

    return Response({"message": "Logged out successfully."})

@api_view(['POST'])
def send_login_code(request):
    serializer = SendLoginCodeSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    phone_number = serializer.validated_data["phone_number"]

    user = User.objects.filter(
        phone_number=phone_number,
        role="user",
        is_phone_verified=True,
        is_active=True,
        status="active",
    ).first()

    if not user:
        return Response(
            {"error": "Customer account not found or inactive."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    now = timezone.now()
    window_start = now - timedelta(minutes=15)
    cooldown_start = now - timedelta(seconds=60)

    recent_codes = PhoneVerification.objects.filter(
        phone=phone_number,
        purpose="login",
        created_at__gte=window_start,
    )

    if recent_codes.filter(
        created_at__gte=cooldown_start
    ).exists():
        return Response(
            {"error": "Please wait before requesting another code."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    if recent_codes.count() >= 5:
        return Response(
            {"error": "Too many code requests. Please try again later."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    PhoneVerification.objects.filter(
        phone=phone_number,
        purpose="login",
    ).delete()

    code = generate_verification_code()

    PhoneVerification.objects.create(
        user=user,
        phone=phone_number,
        code_hash=hash_code(code),
        purpose="login",
        expires_at=now + timedelta(minutes=2),
    )

    send_sms(phone_number, code)

    response_data = {
        "message": "Login code sent successfully.",
    }

    if getattr(settings, "OTP_RETURN_CODE", False):
        response_data["verification_code"] = code

    return Response(response_data, status=status.HTTP_200_OK)


@api_view(['POST'])
def login_with_code(request):
    serializer = LoginWithCodeSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    phone_number = serializer.validated_data["phone_number"]
    code = serializer.validated_data["code"]

    user = User.objects.filter(
        phone_number=phone_number,
        role="user",
        is_phone_verified=True,
        is_active=True,
        status="active",
    ).first()

    if not user:
        return Response(
            {"error": "Customer account not found or inactive."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        verification = (
            PhoneVerification.objects
            .select_for_update()
            .filter(
                user=user,
                phone=phone_number,
                purpose="login",
            )
            .order_by("-created_at")
            .first()
        )

        if not verification:
            return Response(
                {"error": "No login code found for this phone number."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if verification.expires_at <= timezone.now():
            verification.delete()
            return Response(
                {"error": "This code has expired. Please request a new one."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if verification.attempt_count >= 5:
            verification.delete()
            return Response(
                {"error": "Too many failed attempts. Please request a new code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not check_code(code, verification.code_hash):
            verification.attempt_count += 1
            verification.save(update_fields=["attempt_count"])

            if verification.attempt_count >= 5:
                verification.delete()

            return Response(
                {"error": "Incorrect verification code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        verification.delete()

        user.last_login_at = timezone.now()
        user.save(update_fields=["last_login_at"])

        refresh = RefreshToken.for_user(user)

    return Response({
        "data": {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        },
        "message": "Logged in with code successfully.",
    })
@swagger_auto_schema(
    method='post',
    operation_summary="Request password reset",
    operation_description="Sends a 6-digit verification code by SMS to reset the account password. The phone number must belong to a registered account. The code expires in 2 minutes.",
    request_body=RequestPasswordResetSerializer,
    responses={200: "Code sent successfully", 400: "No account found with this phone number"}
)
@api_view(['POST'])
def request_password_reset(request):
    serializer = RequestPasswordResetSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    phone_number = serializer.validated_data['phone_number']
    PhoneVerification.objects.filter(
    phone=phone_number,
    purpose="password_reset",).delete()
    code = generate_verification_code()

    PhoneVerification.objects.create(
        phone=phone_number,
        code_hash=hash_code(code),
        purpose='password_reset',
        expires_at=timezone.now() + timedelta(minutes=2),
    )

    send_sms(phone_number, code)

    return Response({"message": "Password reset code sent successfully."})


@swagger_auto_schema(
    method='post',
    operation_summary="Reset Admin Password",
    request_body=ResetPasswordSerializer,
)
@api_view(['POST'])
def reset_password(request):
    serializer = ResetPasswordSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    phone_number = serializer.validated_data['phone_number'].strip()
    code = serializer.validated_data['code']
    new_password = serializer.validated_data['new_password']

    user = User.objects.filter(
        phone_number=phone_number,
        is_phone_verified=True,
    ).first()

    if not user or user.role not in ("admin", "super_admin"):
        return Response(
            {"error": "Password reset is only available for admin accounts."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if not user.is_active or user.status != "active":
        return Response(
            {"error": "This account is inactive or blocked."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    verification = PhoneVerification.objects.filter(
        phone=phone_number,
        purpose="password_reset",
    ).order_by("-created_at").first()

    if not verification:
        return Response(
            {"error": "No password reset code found for this phone number."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if verification.expires_at <= timezone.now():
        verification.delete()
        return Response(
            {"error": "This code has expired. Please request a new one."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if verification.attempt_count >= 5:
        verification.delete()
        return Response(
            {"error": "Too many failed attempts. Please request a new code."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not check_code(code, verification.code_hash):
        verification.attempt_count += 1
        verification.save(update_fields=["attempt_count"])

        return Response(
            {"error": "Incorrect code."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as e:
        return Response(
            {"new_password": list(e.messages)},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        user.set_password(new_password)
        user.save(update_fields=["password"])

        revoke_user_refresh_tokens(user)
        verification.delete()

    return Response({
        "message": "Password reset successfully."
    })


@swagger_auto_schema(
    method='get',
    operation_summary="List all users",
    operation_description="Returns a list of all users, with optional search by phone number or username. Only accessible by super admins.",
    manual_parameters=[
        openapi.Parameter('search', openapi.IN_QUERY, description="Search by phone number or username", type=openapi.TYPE_STRING),
    ],
    responses={200: UserListSerializer(many=True)}
)
@api_view(['GET'])
@permission_classes([IsSuperUser])
def user_list(request):
    users = User.objects.select_related("profile").all()
    search = request.GET.get('search')
    if search:
       users = users.filter(
            models.Q(phone_number__icontains=search)
            | models.Q(profile__first_name__icontains=search)
            | models.Q(profile__last_name__icontains=search)
        ).distinct()
    serializer = UserListSerializer(users, many=True)
    return Response({
    "data": serializer.data,
    "message": "Users retrieved successfully"
})

@swagger_auto_schema(
    method='post',
    operation_summary="Create a new user",
    operation_description="Creates a new user account directly (without phone verification flow). Only accessible by super admins.",
    request_body=UserCreateSerializer,
    responses={201: UserDetailSerializer, 400: "Invalid data"}
)
@api_view(['POST'])
@permission_classes([IsSuperUser])
def user_create(request):
    serializer = UserCreateSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response(
    {
        "data": UserDetailSerializer(user).data,
        "message": "User created successfully"
    },
    status=status.HTTP_201_CREATED
)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='get',
    operation_summary="Get user detail",
    operation_description="Returns full details of a single user. Only accessible by super admins.",
    responses={200: UserDetailSerializer, 404: "User not found"}
)
@api_view(['GET'])
@permission_classes([IsSuperUser])
def user_detail(request, pk):
    user = get_object_or_404(User, pk=pk)
    serializer = UserDetailSerializer(user)
    return Response({
    "data": serializer.data,
    "message": "User retrieved successfully"
})

@swagger_auto_schema(
    method='put',
    operation_summary="Update a user",
    operation_description="Updates basic information of a user. Only accessible by super admins.",
    request_body=UserUpdateSerializer,
    responses={200: UserDetailSerializer, 400: "Invalid data", 404: "User not found"}
)
@api_view(['PUT'])
@permission_classes([IsSuperUser])
def user_update(request, pk):
    user = get_object_or_404(User, pk=pk)
    serializer = UserUpdateSerializer(user, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({
        "data": UserDetailSerializer(user).data,
        "message": "User updated successfully"
})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a user",
    operation_description="Deletes a user account permanently. Only accessible by super admins.",
    responses={204: "User deleted successfully", 404: "User not found"}
)
@api_view(['DELETE'])
@permission_classes([IsSuperUser])
def user_delete(request, pk):
    user = get_object_or_404(User, pk=pk)
    user.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@swagger_auto_schema(
    method='patch',
    operation_summary="Change user status",
    operation_description="Sets a user's status to active, inactive, or blocked. Only accessible by super admins.",
    request_body=UserStatusSerializer,
    responses={200: UserDetailSerializer, 400: "Invalid data", 404: "User not found"}
)
@api_view(['PATCH'])
@permission_classes([IsSuperUser])
def user_change_status(request, pk):
    user = get_object_or_404(User, pk=pk)
    serializer = UserStatusSerializer(data=request.data)
    if serializer.is_valid():
        user.status = serializer.validated_data['status']
        user.is_active = (user.status == "active")
        user.save(update_fields=["status", "is_active"])
        return Response({
        "data": UserDetailSerializer(user).data,
        "message": "User status updated successfully"
})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='patch',
    operation_summary="Change user role",
    operation_description="Changes a user's role between user, admin, and super admin. Only accessible by super admins.",
    request_body=UserRoleSerializer,
    responses={200: UserDetailSerializer, 400: "Invalid data", 404: "User not found"}
)
@api_view(['PATCH'])
@permission_classes([IsSuperUser])
def user_change_role(request, pk):
    user = get_object_or_404(User, pk=pk)
    serializer = UserRoleSerializer(data=request.data)
    if serializer.is_valid():
        role = serializer.validated_data['role']
        user.role = role
        user.is_staff = role in ('admin', 'super_admin')
        user.is_superuser = (role == 'super_admin')
        user.save()
        return Response({
        "data": UserDetailSerializer(user).data,
        "message": "User role updated successfully"
})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
