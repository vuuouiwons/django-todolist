from typing import Any

from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.auth_api.models import User
from apps.common.exceptions import UnauthorizedError
from apps.common.security import decode_access_token


class JWTAuthentication(BaseAuthentication):
    """DRF authentication guard for protected routes.

    Runs automatically before any view method (get/post/patch/delete) on views
    that list `JWTAuthentication` in `authentication_classes`. On success,
    DRF attaches the returned User to `request.user` and token to `request.auth`.
    """

    def authenticate(self, request: Request) -> tuple[User, str] | None:
        # Step 1: Read and validate the `Authorization: Bearer <token>` header.
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            raise UnauthorizedError("Unauthorized / Missing or Invalid JWT Token")

        parts = auth_header.split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise UnauthorizedError("Unauthorized / Missing or Invalid JWT Token")

        # Step 2: Verify JWT signature and expiration using server secret/algorithm.
        token = parts[1].strip()
        payload = decode_access_token(token)

        # Step 3: Extract the `sub` (user ID) claim and ensure it maps to an existing user.
        subject = payload.get("sub")
        if not subject:
            raise UnauthorizedError("Unauthorized / Missing or Invalid JWT Token")

        try:
            user_id = int(subject)
        except (TypeError, ValueError) as exc:
            raise UnauthorizedError("Unauthorized / Missing or Invalid JWT Token") from exc

        user = User.objects.filter(id=user_id).first()
        if user is None:
            raise UnauthorizedError("Unauthorized / Missing or Invalid JWT Token")

        return user, token

    def authenticate_header(self, request: Request) -> str:
        return "Bearer"


class IsJWTAuthenticated(BasePermission):
    """Verify JWTAuthentication attached a real User model to `request.user`."""

    def has_permission(self, request: Request, view: Any) -> bool:
        return isinstance(request.user, User)
