from datetime import timedelta

from django.db.models import F
from django.utils import timezone

from .context import current_audit_request, hash_session_key
from .models import AdminVisitSession, AuditEvent


IDLE_TIMEOUT = timedelta(minutes=30)


class AdminAuditMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        user = getattr(request, "user", None)

        is_admin = (
            user
            and user.is_authenticated
            and user.is_staff
            and not user.is_superuser
            and user.role == "admin"
        )

        if not is_admin or not request.path.startswith("/admin/"):
            return self.get_response(request)

        token = current_audit_request.set(request)

        try:
            now = timezone.now()

            AdminVisitSession.objects.filter(
                ended_at__isnull=True,
                last_activity_at__lt=now - IDLE_TIMEOUT,
            ).update(
                ended_at=F("last_activity_at")
            )

            self._touch_session(request, now)
            self._record_request(request)

            return self.get_response(request)

        finally:
            current_audit_request.reset(token)

    def _touch_session(self, request, now):

        if not request.session.session_key:
            request.session.save()

        raw_session_key = request.session.session_key

        if not raw_session_key:
            return

        session_key = hash_session_key(raw_session_key)

        session = (
            AdminVisitSession.objects.filter(
                user=request.user,
                session_key=session_key,
                ended_at__isnull=True,
            )
            .order_by("-started_at")
            .first()
        )

        if session is None:
            AdminVisitSession.objects.create(
                user=request.user,
                session_key=session_key,
                started_at=now,
                last_activity_at=now,
            )
        else:
            session.last_activity_at = now
            session.save(update_fields=["last_activity_at"])

    def _record_request(self, request):

        if request.method == "GET":
            AuditEvent.objects.create(
                actor=request.user,
                action="page_view",
                request_path=request.path,
                http_method=request.method,
            )

        elif request.method == "POST":
            action_name = request.POST.get("action")

            if action_name:
                selected_ids = request.POST.getlist(
                    "_selected_action"
                )

                AuditEvent.objects.create(
                    actor=request.user,
                    action="admin_action",
                    request_path=request.path,
                    http_method=request.method,
                    details={
                        "action": action_name,
                        "selected_count": len(selected_ids),
                        "selected_ids": selected_ids[:100],
                    },
                )