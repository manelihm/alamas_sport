from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render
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


@never_cache
@require_http_methods(["GET", "POST"])
def admin_otp_login(request):
    if request.user.is_authenticated:
        if request.user.is_staff and request.user.is_active:
            return redirect("/admin/")
        return redirect("/")

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "send_code":
            phone_number = request.POST.get(
                "phone_number", ""
            ).strip()

            user = User.objects.filter(
                phone_number=phone_number,
                role__in=["admin", "super_admin"],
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
                return render(
                    request,
                    "admin_otp_login.html",
                )

            PhoneVerification.objects.filter(
                user=user,
                purpose="login",
            ).delete()

            code = generate_verification_code()

            PhoneVerification.objects.create(
                user=user,
                phone=phone_number,
                code_hash=hash_code(code),
                purpose="login",
                expires_at=timezone.now() + timedelta(minutes=2),
            )

            send_sms(phone_number, code)

            request.session["admin_otp_phone"] = phone_number

            messages.success(
                request,
                "Verification code sent successfully.",
            )

        elif action == "verify_code":
            phone_number = request.session.get(
                "admin_otp_phone"
            )
            code = request.POST.get("code", "").strip()

            if not phone_number or len(code) != 6 or not code.isdigit():
                messages.error(
                    request,
                    "Invalid verification request.",
                )
                return render(
                    request,
                    "admin_otp_login.html",
                )

            verification = (
                PhoneVerification.objects
                .filter(
                    phone=phone_number,
                    purpose="login",
                    user__role__in=["admin", "super_admin"],
                )
                .order_by("-created_at")
                .first()
            )

            if not verification:
                messages.error(
                    request,
                    "No verification code found. Request a new code.",
                )
                return render(
                    request,
                    "admin_otp_login.html",
                )

            if verification.expires_at <= timezone.now():
                verification.delete()
                messages.error(
                    request,
                    "Verification code has expired.",
                )
                return render(
                    request,
                    "admin_otp_login.html",
                )

            if verification.attempt_count >= 5:
                verification.delete()
                messages.error(
                    request,
                    "Maximum verification attempts exceeded.",
                )
                return render(
                    request,
                    "admin_otp_login.html",
                )

            if not verify_code(code, verification.code_hash):
                verification.attempt_count += 1
                verification.save(
                    update_fields=["attempt_count"]
                )
                messages.error(
                    request,
                    "Incorrect verification code.",
                )
                return render(
                    request,
                    "admin_otp_login.html",
                )

            user = verification.user

            if (
                not user
                or not user.is_active
                or user.status != "active"
                or not user.is_staff
                or user.role not in ["admin", "super_admin"]
            ):
                verification.delete()
                messages.error(
                    request,
                    "This administrator account is not allowed to log in.",
                )
                return render(
                    request,
                    "admin_otp_login.html",
                )

            verification.delete()

            request.session.pop("admin_otp_phone", None)

            login(
                request,
                user,
                backend="django.contrib.auth.backends.ModelBackend",
            )

            user.last_login_at = timezone.now()
            user.save(update_fields=["last_login_at"])

            return redirect("/admin/")

    return render(request, "admin_otp_login.html")
