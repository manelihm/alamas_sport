import hashlib
from contextvars import ContextVar


current_audit_request = ContextVar(
    "current_audit_request",
    default=None,
)


def hash_session_key(session_key):
    if not session_key:
        return ""

    return hashlib.sha256(
        session_key.encode("utf-8")
    ).hexdigest()