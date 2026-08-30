"""Authorization decorators.

``roles_required`` enforces both authentication (valid JWT) and authorization
(the caller's ``role`` claim must be one of the allowed roles).
"""
from __future__ import annotations

from functools import wraps

from flask import abort
from flask_jwt_extended import get_jwt, jwt_required


def roles_required(*roles: str):
    """Require a valid JWT *and* a role in ``roles``.

    Example::

        @roles_required("ADMIN")
        def admin_only():
            ...
    """

    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            claims = get_jwt()
            role = claims.get("role")
            if role not in roles:
                abort(403)
            return fn(*args, **kwargs)

        return wrapper

    return decorator
