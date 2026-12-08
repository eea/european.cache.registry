from flask import current_app

from cache_registry.models.patches import get_patch
from cache_registry.models import db, User


class Unauthorized(Exception):
    pass


class InvalidResponse(Exception):
    pass


class MissingCredentials(Exception):
    pass


def get_auth(user, password):
    """Upstream credentials from the config; refuse to call without them."""
    username = current_app.config.get(user)
    secret = current_app.config.get(password)
    if not username or not secret:
        raise MissingCredentials(f"{user} and {password} must be configured.")
    return username, secret


def patch_users(external_id, users, patch_dict="PATCH_USERS", object_type="company"):
    """Patch the list of contact persons"""
    external_id = str(external_id)
    patch = get_patch(patch_dict, {})
    if external_id in patch:
        print(f"Patching {object_type} users: {external_id}")
        users.extend(patch[external_id])
        return users, True
    return users, False


def cleanup_unused_users():
    """Remove users that do not have a company attached"""
    unused_users = User.query.filter_by(undertakings=None, auditors=None)

    print("Removing", unused_users.count(), "unused users")
    for u in unused_users:
        db.session.delete(u)
        current_app.logger.info(
            f"User {u.username} with email {u.email} has been deleted"
        )
