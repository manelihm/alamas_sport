from django.conf import settings
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import PermissionDenied
from rest_framework.authentication import CSRFCheck


class CookieJWTAuthentication(JWTAuthentication):

    def authenticate(self, request):
        header = self.get_header(request)

        if header is not None:
            return super().authenticate(request)

        cookie_name = getattr(
            settings,
            "AUTH_ACCESS_COOKIE",
            "access_token",
        )

        raw_token = request.COOKIES.get(cookie_name)

        if raw_token is None:
            return None

        validated_token = self.get_validated_token(raw_token)

        self.enforce_csrf(request)

        return self.get_user(validated_token), validated_token

    def enforce_csrf(self, request):
        django_request = request._request

        check = CSRFCheck(lambda request: None)
        check.process_request(django_request)

        reason = check.process_view(
            django_request,
            None,
            (),
            {},
        )

        if reason:
            raise PermissionDenied(f"CSRF Failed: {reason}")