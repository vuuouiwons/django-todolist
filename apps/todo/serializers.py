from rest_framework import serializers

from apps.common.datetime_utils import format_iso_datetime
from apps.todo.models import Todo


class CreateTodoSerializer(serializers.Serializer):
    """Input payload for creating a single todo item."""

    message = serializers.CharField(min_length=1, max_length=500, trim_whitespace=False)
    check = serializers.BooleanField(default=False, required=False)


class UpdateTodoSerializer(serializers.Serializer):
    """Partial update payload for mutating a single todo item by ID."""

    message = serializers.CharField(
        min_length=1,
        max_length=500,
        trim_whitespace=False,
        required=False,
        allow_null=True,
    )
    check = serializers.BooleanField(required=False, allow_null=True)


class UpdateTodoEntrySerializer(UpdateTodoSerializer):
    """Single todo update targeting a specific database ID in a bulk PATCH."""

    id = serializers.IntegerField(min_value=1)


def serialize_todo(todo: Todo) -> dict[str, object]:
    """Map a Todo model instance to the API response payload."""
    return {
        "id": todo.id,
        "userId": todo.user_id,
        "message": todo.message,
        "check": todo.is_checked,
        "createdAt": format_iso_datetime(todo.created_at),
        "updatedAt": format_iso_datetime(todo.updated_at),
    }
