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
from apps.todolist.models import Todolist
from apps.todolist.serializers import (
    CreateTodolistSerializer,
    CreateTodolistsWrappedSerializer,
    UpdateTodolistEntrySerializer,
    serialize_todolist,
)


class TodolistListCreateView(APIView):
    """Collection endpoint for /api/v1/todolist (GET, POST, PATCH, DELETE).

    DRF runs JWTAuthentication and IsJWTAuthenticated before any method below,
    guaranteeing `request.user` is the authenticated User instance.
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsJWTAuthenticated]

    def get(self, request: Request) -> Response:
        # Step 1: Parse and validate query parameters (`page`, `limit`, `search`).
        page, limit = parse_pagination_params(request.query_params)
        search = request.query_params.get("search")

        # Step 2: Build a lazy QuerySet scoped to the authenticated user.
        queryset = Todolist.objects.filter(user_id=request.user.id)
        if search is not None:
            cleaned_search = search.strip()
            if cleaned_search:
                queryset = queryset.filter(title__icontains=cleaned_search)

        # Step 3: Evaluate COUNT(*) and fetch the requested page slice.
        total_items = queryset.count()
        offset = (page - 1) * limit
        items = list(queryset.order_by("id")[offset : offset + limit])

        # Step 4: Return serialized records alongside pagination metadata.
        return Response(
            {
                "data": [serialize_todolist(item) for item in items],
                "pagination": calculate_pagination_metadata(
                    page=page,
                    limit=limit,
                    total_items=total_items,
                ),
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request: Request) -> Response:
        # Dispatch based on payload shape: list (bulk), {items: [...]} (wrapped bulk),
        # or dict (single creation).
        payload = request.data

        if isinstance(payload, list):
            if not payload:
                raise DomainValidationError("Titles list cannot be empty")
            serializer = CreateTodolistSerializer(data=payload, many=True)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            return self._create_bulk(request.user.id, serializer.validated_data)

        if isinstance(payload, dict) and "items" in payload:
            serializer = CreateTodolistsWrappedSerializer(data=payload)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            return self._create_bulk(request.user.id, serializer.validated_data["items"])

        if isinstance(payload, dict):
            serializer = CreateTodolistSerializer(data=payload)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            cleaned_title = serializer.validated_data["title"].strip()
            if not cleaned_title:
                raise DomainValidationError("Title cannot be empty")
            now = utc_now()
            entity = Todolist.objects.create(
                user_id=request.user.id,
                title=cleaned_title,
                created_at=now,
                updated_at=now,
            )
            return Response(
                {
                    "message": "Todolist(s) created successfully",
                    "data": serialize_todolist(entity),
                },
                status=status.HTTP_201_CREATED,
            )

        raise DomainValidationError("body: Input should be a valid object or array")

    def _create_bulk(self, user_id: int, items: list[dict[str, str]]) -> Response:
        cleaned_titles = [item["title"].strip() for item in items if item["title"].strip()]
        if not cleaned_titles:
            raise DomainValidationError("Titles list cannot be empty")
        now = utc_now()
        with transaction.atomic():
            entities = [
                Todolist.objects.create(
                    user_id=user_id,
                    title=title,
                    created_at=now,
                    updated_at=now,
                )
                for title in cleaned_titles
            ]
        return Response(
            {
                "message": "Todolist(s) created successfully",
                "data": [serialize_todolist(entity) for entity in entities],
            },
            status=status.HTTP_201_CREATED,
        )

    def patch(self, request: Request) -> Response:
        payload = request.data

        if isinstance(payload, list):
            if not payload:
                raise DomainValidationError("Update items cannot be empty")
            serializer = UpdateTodolistEntrySerializer(data=payload, many=True)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            return self._update_bulk(request.user.id, serializer.validated_data)

        if isinstance(payload, dict):
            serializer = UpdateTodolistEntrySerializer(data=payload)
            if not serializer.is_valid():
                raise DomainValidationError(format_serializer_error(serializer.errors))
            cleaned_title = serializer.validated_data["title"].strip()
            if not cleaned_title:
                raise DomainValidationError("Title cannot be empty")
            entity = Todolist.objects.filter(
                id=serializer.validated_data["id"],
                user_id=request.user.id,
            ).first()
            if entity is None:
                raise EntityNotFoundError("Resource Not Found")
            entity.title = cleaned_title
            entity.updated_at = utc_now()
            entity.save(update_fields=["title", "updated_at"])
            return Response(
                {
                    "message": "Todolist(s) updated successfully",
                    "data": serialize_todolist(entity),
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
            existing = list(
                Todolist.objects.filter(id__in=requested_ids, user_id=user_id)
            )
            entities_by_id = {entity.id: entity for entity in existing}
            if len(entities_by_id) != len(requested_ids):
                raise EntityNotFoundError("Resource Not Found")

            now = utc_now()
            updated_entities: list[Todolist] = []
            for entry in entries:
                cleaned_title = str(entry["title"]).strip()
                if not cleaned_title:
                    raise DomainValidationError("Title cannot be empty")
                entity = entities_by_id[int(entry["id"])]
                entity.title = cleaned_title
                entity.updated_at = now
                entity.save(update_fields=["title", "updated_at"])
                updated_entities.append(entity)

        return Response(
            {
                "message": "Todolist(s) updated successfully",
                "data": [serialize_todolist(entity) for entity in updated_entities],
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request: Request) -> Response:
        serializer = BulkDeleteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            raise DomainValidationError(format_serializer_error(serializer.errors))
        requested_ids = serializer.validated_data["ids"]
        unique_ids = list(dict.fromkeys(requested_ids))
        deleted_count, _ = Todolist.objects.filter(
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


class TodolistDetailView(APIView):
    """Single-item endpoint for /api/v1/todolist/<id> (GET, PATCH, DELETE)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsJWTAuthenticated]

    def get(self, request: Request, id: str) -> Response:
        todolist_id = parse_positive_int_id(id)
        entity = Todolist.objects.filter(id=todolist_id, user_id=request.user.id).first()
        if entity is None:
            raise EntityNotFoundError("Resource Not Found")
        return Response({"data": serialize_todolist(entity)}, status=status.HTTP_200_OK)

    def patch(self, request: Request, id: str) -> Response:
        todolist_id = parse_positive_int_id(id)
        serializer = CreateTodolistSerializer(data=request.data)
        if not serializer.is_valid():
            raise DomainValidationError(format_serializer_error(serializer.errors))
        cleaned_title = serializer.validated_data["title"].strip()
        if not cleaned_title:
            raise DomainValidationError("Title cannot be empty")
        entity = Todolist.objects.filter(id=todolist_id, user_id=request.user.id).first()
        if entity is None:
            raise EntityNotFoundError("Resource Not Found")
        entity.title = cleaned_title
        entity.updated_at = utc_now()
        entity.save(update_fields=["title", "updated_at"])
        return Response(
            {
                "message": "Todolist updated successfully",
                "data": serialize_todolist(entity),
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request: Request, id: str) -> Response:
        todolist_id = parse_positive_int_id(id)
        entity = Todolist.objects.filter(id=todolist_id, user_id=request.user.id).first()
        if entity is None:
            raise EntityNotFoundError("Resource Not Found")
        entity.delete()
        return Response(
            {
                "message": "Todolist deleted successfully",
                "id": todolist_id,
            },
            status=status.HTTP_200_OK,
        )
