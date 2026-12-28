from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from app_auth.models import User, PhoneVerification
from app_auth.utils import (
    generate_verification_code,
    hash_code,
    verify_code,
    send_sms,
)


OTP_EXPIRY_MINUTES = 2
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_SENDS = 5
OTP_SEND_WINDOW_MINUTES = 15
OTP_MAX_ATTEMPTS = 5
ADMIN_OTP_SESSION_KEY = "admin_otp_phone"


def _render_login(request):
    return render(request, "admin_otp_login.html")


def _clear_admin_otp_session(request):
    request.session.pop(ADMIN_OTP_SESSION_KEY, None)


@never_cache
@require_http_methods(["GET", "POST"])
def admin_otp_login(request):
    if request.user.is_authenticated:
        if (
            request.user.is_active
            and request.user.is_staff
            and request.user.role in ("admin", "super_admin")
        ):
            return redirect("admin:index")

        return redirect("/")

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "send_code":
            phone_number = request.POST.get(
                "phone_number", ""
            ).strip()

            user = User.objects.filter(
                phone_number=phone_number,
                role__in=("admin", "super_admin"),
                is_phone_verified=True,
                is_active=True,
                status="active",
                is_staff=True,
            ).first()

            if not user:
                messages.error(
                    request,
                    "Invalid account or inactive administrator.",
                )
                return _render_login(request)

            now = timezone.now()
            window_start = now - timedelta(
                minutes=OTP_SEND_WINDOW_MINUTES
            )

            recent_codes = PhoneVerification.objects.filter(
                user=user,
                purpose="admin_login",
                created_at__gte=window_start,
            ).order_by("-created_at")

            if recent_codes.filter(
                created_at__gte=now - timedelta(
                    seconds=OTP_RESEND_COOLDOWN_SECONDS
                )
            ).exists():
                messages.error(
                    request,
                    "Please wait before requesting another code.",
                )
                return _render_login(request)

            if recent_codes.count() >= OTP_MAX_SENDS:
                messages.error(
                    request,
                    "Too many code requests. Please try again later.",
                )
                return _render_login(request)

            code = generate_verification_code()

            PhoneVerification.objects.create(
                user=user,
                phone=phone_number,
                code_hash=hash_code(code),
                purpose="admin_login",
                expires_at=now + timedelta(
                    minutes=OTP_EXPIRY_MINUTES
                ),
            )

            send_sms(phone_number, code)

            request.session[ADMIN_OTP_SESSION_KEY] = phone_number
            request.session.set_expiry(300)

            messages.success(
                request,
                "Verification code sent successfully.",
            )
            return _render_login(request)

        if action == "verify_code":
            phone_number = request.session.get(
                ADMIN_OTP_SESSION_KEY
            )
            code = request.POST.get("code", "").strip()

            if (
                not phone_number
                or len(code) != 6
                or not code.isdigit()
            ):
                _clear_admin_otp_session(request)
                messages.error(
                    request,
                    "Invalid verification request. Please request a new code.",
                )
                return _render_login(request)

            verification = (
                PhoneVerification.objects
                .filter(
                    phone=phone_number,
                    purpose="admin_login",
                    user__phone_number=phone_number,
                    user__role__in=("admin", "super_admin"),
                    user__is_active=True,
                    user__is_staff=True,
                    user__is_phone_verified=True,
                    user__status="active",
                )
                .select_related("user")
                .order_by("-created_at")
                .first()
            )
            if not verification:
                _clear_admin_otp_session(request)
                messages.error(
                    request,
                    "No verification code found. Request a new code.",
                )
                return _render_login(request)

            if verification.expires_at <= timezone.now():
                verification.delete()
                _clear_admin_otp_session(request)
                messages.error(
                    request,
                    "Verification code has expired. Request a new code.",
                )
                return _render_login(request)

            if verification.attempt_count >= OTP_MAX_ATTEMPTS:
                verification.delete()
                _clear_admin_otp_session(request)
                messages.error(
                    request,
                    "Maximum verification attempts exceeded. Request a new code.",
                )
                return _render_login(request)

            if not verify_code(code, verification.code_hash):
                verification.attempt_count += 1
                verification.save(
                    update_fields=["attempt_count"]
                )

                if verification.attempt_count >= OTP_MAX_ATTEMPTS:
                    verification.delete()
                    _clear_admin_otp_session(request)
                    messages.error(
                        request,
                        "Maximum verification attempts exceeded. Request a new code.",
                    )
                else:
                    messages.error(
                        request,
                        "Incorrect verification code.",
                    )

                return _render_login(request)

            user = verification.user

            if (
                not user
                or not user.is_active
                or user.status != "active"
                or not user.is_staff
                or not user.is_phone_verified
                or user.role not in ("admin", "super_admin")
            ):
                PhoneVerification.objects.filter(
                    user=user,
                    purpose="admin_login",
                ).delete()

                _clear_admin_otp_session(request)
                messages.error(
                    request,
                    "This administrator account is not allowed to log in.",
                )
                return _render_login(request)

            PhoneVerification.objects.filter(
                user=user,
                purpose="admin_login",
            ).delete()

            _clear_admin_otp_session(request)

            login(
                request,
                user,
                backend="django.contrib.auth.backends.ModelBackend",
            )

            user.last_login_at = timezone.now()
            user.save(update_fields=["last_login_at"])

            return redirect("admin:index")

        messages.error(request, "Invalid request.")

    return _render_login(request)
