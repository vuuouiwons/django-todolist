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
    """Register a new user account."""

    def post(self, request: Request) -> Response:
        serializer = AuthRequestSerializer(data=request.data)
        if not serializer.is_valid():
            raise DomainValidationError(format_serializer_error(serializer.errors))

        normalized_email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]

        if User.objects.filter(email=normalized_email).exists():
            raise ConflictError("Email already exists")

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
    """Authenticate a user and issue a signed JWT access token."""

    def post(self, request: Request) -> Response:
        serializer = AuthRequestSerializer(data=request.data)
        if not serializer.is_valid():
            raise DomainValidationError(format_serializer_error(serializer.errors))

        normalized_email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]

        user = User.objects.filter(email=normalized_email).first()
        if user is None or not verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid credentials")

        token = create_access_token({"sub": str(user.id), "email": user.email})
        return Response(
            {
                "message": "Login successful",
                "token": token,
                "data": serialize_user(user),
            },
            status=status.HTTP_200_OK,
        )
