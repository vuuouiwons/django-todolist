from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """Public liveness check endpoint used by Docker healthcheck and monitors.

    No authentication_classes or permission_classes are set, so DRF skips
    JWT verification and invokes `get()` directly.
    """

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"}, status=status.HTTP_200_OK)
