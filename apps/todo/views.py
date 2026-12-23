from django.db import transaction
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.auth_api.authentication import IsJWTAuthenticated, JWTAuthentication
from apps.common.datetime_utils import utc_now
from apps.common.exceptions import (
    DomainValidationError,
    EntityNotFoundError,
    format_serializer_error,
)
from apps.common.pagination import (
    BulkDeleteRequestSerializer,
    calculate_pagination_metadata,
    parse_pagination_params,
    parse_positive_int_id,
)
from apps.todo.models import Todo
from apps.todo.serializers import (
    CreateTodoSerializer,
    UpdateTodoEntrySerializer,
    UpdateTodoSerializer,
    serialize_todo,
)


def _parse_optional_bool_param(raw_value: str | None) -> bool | None:
    if raw_value is None:
        return None
    normalized = raw_value.strip().lower()
    if normalized in {"true", "1", "yes", "on"}:
        return True
    if normalized in {"false", "0", "no", "off"}:
        return False
    raise DomainValidationError(
        "query.check: Input should be a valid boolean, unable to interpret input"
    )


def _apply_todo_update(entity: Todo, data: dict[str, object], timestamp) -> None:
    if "message" in data and data["message"] is not None:
        cleaned_message = str(data["message"]).strip()
        if not cleaned_message:
            raise DomainValidationError("Message cannot be empty")
        entity.message = cleaned_message
    if "check" in data and data["check"] is not None:
        entity.is_checked = bool(data["check"])
    entity.updated_at = timestamp


class TodoListCreateView(APIView):
    """Collection endpoint for /api/v1/todo (GET, POST, PATCH, DELETE).

    DRF runs JWTAuthentication and IsJWTAuthenticated before any method below,
    guaranteeing `request.user` is the authenticated User instance.
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsJWTAuthenticated]

    def get(self, request: Request) -> Response:
        # Step 1: Parse and validate query parameters (`page`, `limit`, `search`, `check`).
        page, limit = parse_pagination_params(request.query_params)
        search = request.query_params.get("search")
        check = _parse_optional_bool_param(request.query_params.get("check"))

        # Step 2: Build a lazy QuerySet scoped to the authenticated user.
        queryset = Todo.objects.filter(user_id=request.user.id)
        if search is not None:
            cleaned_search = search.strip()
            if cleaned_search:
                queryset = queryset.filter(message__icontains=cleaned_search)
        if check is not None:
            queryset = queryset.filter(is_checked=check)

        # Step 3: Evaluate COUNT(*) and fetch the requested page slice.
        total_items = queryset.count()
        offset = (page - 1) * limit
        items = list(queryset.order_by("id")[offset : offset + limit])

        # Step 4: Return serialized records alongside pagination metadata.
        return Response(
            {
                "data": [serialize_todo(item) for item in items],
                "pagination": calculate_pagination_metadata(
                    page=page,
                    limit=limit,
                    total_items=total_items,
                ),
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request: Request) -> Response:
        # Dispatch based on payload shape: list (bulk) or dict (single creation).
        payload = request.data

        if isinstance(payload, list):
            if not payload:
                raise DomainValidationError("Items list cannot be empty")
            serializer = CreateTodoSerializer(data=payload, many=True)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            return self._create_bulk(request.user.id, serializer.validated_data)

        if isinstance(payload, dict):
            serializer = CreateTodoSerializer(data=payload)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            cleaned_message = serializer.validated_data["message"].strip()
            if not cleaned_message:
                raise DomainValidationError("Message cannot be empty")
            now = utc_now()
            entity = Todo.objects.create(
                user_id=request.user.id,
                message=cleaned_message,
                is_checked=bool(serializer.validated_data.get("check", False)),
                created_at=now,
                updated_at=now,
            )
            return Response(
                {
                    "message": "Todo(s) created successfully",
                    "data": serialize_todo(entity),
                },
                status=status.HTTP_201_CREATED,
            )

        raise DomainValidationError("body: Input should be a valid object or array")

    def _create_bulk(self, user_id: int, items: list[dict[str, object]]) -> Response:
        if not items:
            raise DomainValidationError("Items list cannot be empty")
        now = utc_now()
        to_create: list[tuple[str, bool]] = []
        for item in items:
            cleaned_message = str(item["message"]).strip()
            if cleaned_message:
                to_create.append((cleaned_message, bool(item.get("check", False))))
        if not to_create:
            raise DomainValidationError("No valid items provided")

        with transaction.atomic():
            entities = [
                Todo.objects.create(
                    user_id=user_id,
                    message=msg,
                    is_checked=checked,
                    created_at=now,
                    updated_at=now,
                )
                for msg, checked in to_create
            ]
        return Response(
            {
                "message": "Todo(s) created successfully",
                "data": [serialize_todo(entity) for entity in entities],
            },
            status=status.HTTP_201_CREATED,
        )

    def patch(self, request: Request) -> Response:
        payload = request.data

        if isinstance(payload, list):
            if not payload:
                raise DomainValidationError("Update items cannot be empty")
            serializer = UpdateTodoEntrySerializer(data=payload, many=True)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            return self._update_bulk(request.user.id, serializer.validated_data)

        if isinstance(payload, dict):
            serializer = UpdateTodoEntrySerializer(data=payload)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            entity = Todo.objects.filter(
                id=serializer.validated_data["id"],
                user_id=request.user.id,
            ).first()
            if entity is None:
                raise EntityNotFoundError("Resource Not Found")
            _apply_todo_update(entity, serializer.validated_data, utc_now())
            entity.save(update_fields=["message", "is_checked", "updated_at"])
            return Response(
                {
                    "message": "Todo(s) updated successfully",
                    "data": serialize_todo(entity),
                },
                status=status.HTTP_200_OK,
            )

        raise DomainValidationError("body: Input should be a valid object or array")

    def _update_bulk(self, user_id: int, entries: list[dict[str, object]]) -> Response:
        if not entries:
            raise DomainValidationError("Update items cannot be empty")
        requested_ids = list(dict.fromkeys(int(entry["id"]) for entry in entries))
        # Wrap the bulk update in a transaction so a missing/unowned ID rolls back
        # every change instead of leaving partial updates behind.
        with transaction.atomic():
            existing = list(Todo.objects.filter(id__in=requested_ids, user_id=user_id))
            entities_by_id = {entity.id: entity for entity in existing}
            if len(entities_by_id) != len(requested_ids):
                raise EntityNotFoundError("Resource Not Found")

            now = utc_now()
            updated_entities: list[Todo] = []
            for entry in entries:
                entity = entities_by_id[int(entry["id"])]
                _apply_todo_update(entity, entry, now)
                entity.save(update_fields=["message", "is_checked", "updated_at"])
                updated_entities.append(entity)

        return Response(
            {
                "message": "Todo(s) updated successfully",
                "data": [serialize_todo(entity) for entity in updated_entities],
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request: Request) -> Response:
        serializer = BulkDeleteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            raise DomainValidationError(format_serializer_error(serializer.errors))
        requested_ids = serializer.validated_data["ids"]
        unique_ids = list(dict.fromkeys(requested_ids))
        deleted_count, _ = Todo.objects.filter(
            user_id=request.user.id,
            id__in=unique_ids,
        ).delete()
        return Response(
            {
                "message": "Items deleted successfully",
                "deletedCount": deleted_count,
                "requestedIDs": requested_ids,
            },
            status=status.HTTP_200_OK,
        )


class TodoDetailView(APIView):
    """Single-item endpoint for /api/v1/todo/<id> (GET, PATCH, DELETE)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsJWTAuthenticated]

    def get(self, request: Request, id: str) -> Response:
        todo_id = parse_positive_int_id(id)
        entity = Todo.objects.filter(id=todo_id, user_id=request.user.id).first()
        if entity is None:
            raise EntityNotFoundError("Resource Not Found")
        return Response({"data": serialize_todo(entity)}, status=status.HTTP_200_OK)

    def patch(self, request: Request, id: str) -> Response:
        todo_id = parse_positive_int_id(id)
        serializer = UpdateTodoSerializer(data=request.data)
        if not serializer.is_valid():
            raise DomainValidationError(format_serializer_error(serializer.errors))
        entity = Todo.objects.filter(id=todo_id, user_id=request.user.id).first()
        if entity is None:
            raise EntityNotFoundError("Resource Not Found")
        _apply_todo_update(entity, serializer.validated_data, utc_now())
        entity.save(update_fields=["message", "is_checked", "updated_at"])
        return Response(
            {
                "message": "Todo updated successfully",
                "data": serialize_todo(entity),
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request: Request, id: str) -> Response:
        todo_id = parse_positive_int_id(id)
        entity = Todo.objects.filter(id=todo_id, user_id=request.user.id).first()
        if entity is None:
            raise EntityNotFoundError("Resource Not Found")
        entity.delete()
        return Response(
            {
                "message": "Todo deleted successfully",
                "id": todo_id,
            },
            status=status.HTTP_200_OK,
        )
