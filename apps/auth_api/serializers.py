from rest_framework import serializers

from apps.auth_api.models import User
from apps.common.datetime_utils import format_iso_datetime


class AuthRequestSerializer(serializers.Serializer):
    """Credentials payload for user registration and login."""

    email = serializers.EmailField()
    password = serializers.CharField(min_length=6, trim_whitespace=False)


def serialize_user(user: User) -> dict[str, object]:
    """Map a User model instance to the API response payload."""
    return {
        "id": user.id,
        "email": user.email,
        "createdAt": format_iso_datetime(user.created_at),
    }
