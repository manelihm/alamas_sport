from http.cookies import SimpleCookie

from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError


@database_sync_to_async
def get_user_from_token(raw_token):
    try:
        authentication = JWTAuthentication()
        validated_token = authentication.get_validated_token(raw_token)
        return authentication.get_user(validated_token)
    except (InvalidToken, TokenError, AuthenticationFailed):
        return AnonymousUser()


class JWTCookieAuthMiddleware:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        scope = dict(scope)

        current_user = scope.get("user")

        if current_user and current_user.is_authenticated:
            return await self.inner(scope, receive, send)

        headers = dict(scope.get("headers", []))
        cookie_header = headers.get(b"cookie", b"").decode(
            "latin1"
        )

        cookies = SimpleCookie()
        cookies.load(cookie_header)

        access_cookie = cookies.get("access_token")

        if access_cookie:
            user = await get_user_from_token(
                access_cookie.value
            )

            if user.is_authenticated:
                scope["user"] = user

        return await self.inner(scope, receive, send)