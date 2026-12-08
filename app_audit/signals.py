import json

from django.apps import apps
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models.signals import (
    pre_save,
    post_save,
    pre_delete,
    post_delete,
    m2m_changed,
)
from django.dispatch import receiver
from django.utils import timezone

from .models import AdminVisitSession, AuditEvent
from .context import hash_session_key

SENSITIVE_FIELD_PARTS = (
    "password",
    "token",
    "secret",
    "otp",
    "verification",
    "phone",
    "email",
    "authorization",
    "cookie",
    "api_key",
    "private_key",
    "code_hash",
)


def _is_sensitive(field_name):
    name = field_name.lower()
    return any(part in name for part in SENSITIVE_FIELD_PARTS)


def _json_value(value):
    return json.loads(
        DjangoJSONEncoder().encode(value)
    )


def _snapshot(instance):
    result = {}

    for field in instance._meta.concrete_fields:

        if _is_sensitive(field.name):
            continue

        value = getattr(instance, field.attname, None)

        if hasattr(value, "name"):
            value = value.name

        result[field.name] = _json_value(value)

    return result


def _current_admin(request):
    if request is None:
        return None

    user = getattr(request, "user", None)

    if not user or not user.is_authenticated:
        return None

    if (
        user.is_staff
        and not user.is_superuser
        and user.role == "admin"
        and request.path.startswith("/admin/")
    ):
        return user

    return None


def _request_data():
    from .context import current_audit_request

    request = current_audit_request.get()

    return request, _current_admin(request)


def _create_event(
    actor,
    action,
    instance=None,
    changes=None,
    details=None,
    request=None,
):
    if not actor:
        return

    AuditEvent.objects.create(
        actor=actor,
        action=action,
        model_label=(
            instance._meta.label
            if instance is not None
            else ""
        ),
        object_pk=(
            str(instance.pk)
            if instance is not None and instance.pk
            else ""
        ),
        object_repr=(
            f"{instance._meta.verbose_name} #{instance.pk}"
            if instance is not None
            else ""
        ),
        request_path=(
            request.path
            if request is not None
            else ""
        ),
        http_method=(
            request.method
            if request is not None
            else ""
        ),
        changes=changes or {},
        details=details or {},
    )


def _pre_save(sender, instance, **kwargs):

    if instance.pk:
        old_values = (
            sender._base_manager
            .filter(pk=instance.pk)
            .first()
        )

        instance._audit_old_values = (
            _snapshot(old_values)
            if old_values
            else {}
        )
    else:
        instance._audit_old_values = {}


def _post_save(sender, instance, created, **kwargs):

    request, actor = _request_data()

    if not actor:
        return

    old_values = getattr(
        instance,
        "_audit_old_values",
        {},
    )

    new_values = _snapshot(instance)

    if created:
        changes = {
            key: {
                "old": None,
                "new": value,
            }
            for key, value in new_values.items()
        }

        action = "create"

    else:
        changes = {}

        for key, new_value in new_values.items():

            old_value = old_values.get(key)

            if old_value != new_value:
                changes[key] = {
                    "old": old_value,
                    "new": new_value,
                }

        if not changes:
            return

        action = "update"

    _create_event(
        actor=actor,
        action=action,
        instance=instance,
        changes=changes,
        request=request,
    )


def _pre_delete(sender, instance, **kwargs):
    instance._audit_old_values = _snapshot(instance)


def _post_delete(sender, instance, **kwargs):

    request, actor = _request_data()

    if not actor:
        return

    _create_event(
        actor=actor,
        action="delete",
        instance=instance,
        changes={
            "deleted_record": getattr(
                instance,
                "_audit_old_values",
                {},
            )
        },
        request=request,
    )


def _m2m_handler(field_name):

    def handler(
        sender,
        instance,
        action,
        reverse,
        model,
        pk_set,
        **kwargs,
    ):
        if action not in (
            "post_add",
            "post_remove",
            "post_clear",
        ):
            return

        request, actor = _request_data()

        if not actor:
            return

        _create_event(
            actor=actor,
            action="update",
            instance=instance,
            changes={
                field_name: {
                    "operation": action,
                    "related_ids": sorted(
                        str(pk) for pk in (pk_set or [])
                    ),
                }
            },
            request=request,
        )

    return handler


def connect_model_signals():

    for model in apps.get_models():

        if model in (AdminVisitSession, AuditEvent):
            continue

        pre_save.connect(
            _pre_save,
            sender=model,
            weak=False,
            dispatch_uid=f"audit_pre_save_{model._meta.label_lower}",
        )

        post_save.connect(
            _post_save,
            sender=model,
            weak=False,
            dispatch_uid=f"audit_post_save_{model._meta.label_lower}",
        )

        pre_delete.connect(
            _pre_delete,
            sender=model,
            weak=False,
            dispatch_uid=f"audit_pre_delete_{model._meta.label_lower}",
        )

        post_delete.connect(
            _post_delete,
            sender=model,
            weak=False,
            dispatch_uid=f"audit_post_delete_{model._meta.label_lower}",
        )

        for field in model._meta.many_to_many:

            m2m_changed.connect(
                _m2m_handler(field.name),
                sender=field.remote_field.through,
                weak=False,
                dispatch_uid=(
                    f"audit_m2m_{model._meta.label_lower}_{field.name}"
                ),
            )


@receiver(user_logged_in)
def log_admin_login(sender, request, user, **kwargs):

    if (
        not user.is_staff
        or user.is_superuser
        or user.role != "admin"
    ):
        return

    now = timezone.now()
    raw_session_key = request.session.session_key

    if not raw_session_key:
        request.session.save()
        raw_session_key = request.session.session_key

    session_key = hash_session_key(raw_session_key)
    if session_key:
        AdminVisitSession.objects.create(
            user=user,
            session_key=session_key,
            started_at=now,
            last_activity_at=now,
        )

    _create_event(
        actor=user,
        action="login",
        request=request,
    )


@receiver(user_logged_out)
def log_admin_logout(sender, request, user, **kwargs):

    if not user:
        return

    if (
        not user.is_staff
        or user.is_superuser
        or user.role != "admin"
    ):
        return

    now = timezone.now()
    raw_session_key = (
        request.session.session_key
        if request
        else None
    )

    session_key = hash_session_key(raw_session_key)

    if session_key:
        AdminVisitSession.objects.filter(
            user=user,
            session_key=session_key,
            ended_at__isnull=True,
        ).update(
            ended_at=now,
            last_activity_at=now,
        )

    _create_event(
        actor=user,
        action="logout",
        request=request,
    )


connect_model_signals()
