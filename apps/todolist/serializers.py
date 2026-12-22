from rest_framework import serializers

from apps.common.datetime_utils import format_iso_datetime
from apps.todolist.models import Todolist


class CreateTodolistSerializer(serializers.Serializer):
    """Input payload for creating or updating a single todolist title."""

    title = serializers.CharField(min_length=1, max_length=255, trim_whitespace=False)


class CreateTodolistsWrappedSerializer(serializers.Serializer):
    """Wrapped bulk creation payload containing a list of todolist inputs."""

    items = CreateTodolistSerializer(many=True, allow_empty=False)


class UpdateTodolistEntrySerializer(serializers.Serializer):
    """Input payload for updating a todolist identified by its database ID."""

    id = serializers.IntegerField(min_value=1)
    title = serializers.CharField(min_length=1, max_length=255, trim_whitespace=False)


def serialize_todolist(todolist: Todolist) -> dict[str, object]:
    """Map a Todolist model instance to the API response payload."""
    return {
        "id": todolist.id,
        "userId": todolist.user_id,
        "title": todolist.title,
        "createdAt": format_iso_datetime(todolist.created_at),
        "updatedAt": format_iso_datetime(todolist.updated_at),
    }
