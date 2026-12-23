from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.auth_api.models import User
from apps.auth_api.serializers import AuthRequestSerializer, serialize_user
from apps.common.exceptions import (
    AuthenticationError,
    ConflictError,
    DomainValidationError,
    format_serializer_error,
)
from apps.common.security import create_access_token, hash_password, verify_password


class RegisterView(APIView):
    """Public endpoint: POST /api/v1/register (opts out of global JWT auth)."""

    authentication_classes = []
    permission_classes = []

    def post(self, request: Request) -> Response:
        # Step 1: Validate request body shape (valid email, password length >= 6).
        serializer = AuthRequestSerializer(data=request.data)
        if not serializer.is_valid():
            raise DomainValidationError(format_serializer_error(serializer.errors))

        # Step 2: Normalize email so duplicates differing only by case/spaces collide.
        normalized_email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]

        # Step 3: Enforce uniqueness before hashing to avoid unnecessary bcrypt work.
        if User.objects.filter(email=normalized_email).exists():
            raise ConflictError("Email already exists")

        # Step 4: Hash the password with bcrypt, persist user, and return 201.
        user = User.objects.create(
            email=normalized_email,
            password_hash=hash_password(password),
        )
        return Response(
            {
                "message": "User registered successfully",
                "data": serialize_user(user),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Public endpoint: POST /api/v1/login (opts out of global JWT auth)."""

    authentication_classes = []
    permission_classes = []

    def post(self, request: Request) -> Response:
        # Step 1: Validate request body shape.
        serializer = AuthRequestSerializer(data=request.data)
        if not serializer.is_valid():
            raise DomainValidationError(format_serializer_error(serializer.errors))

        # Step 2: Look up user by normalized email and verify bcrypt hash.
        # Both failure cases return the same 401 message to avoid leaking accounts.
        normalized_email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]

        user = User.objects.filter(email=normalized_email).first()
        if user is None or not verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid credentials")

        # Step 3: Mint a signed JWT containing the user ID (`sub`) and email, then return 200.
        token = create_access_token({"sub": str(user.id), "email": user.email})
        return Response(
            {
                "message": "Login successful",
                "token": token,
                "data": serialize_user(user),
            },
            status=status.HTTP_200_OK,
        )
