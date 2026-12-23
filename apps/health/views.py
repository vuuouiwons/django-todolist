from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """Public liveness check endpoint used by Docker healthcheck and monitors.

    Explicitly opts out of the global JWT defaults in config/settings.py so
    health checks can call `get()` without a token.
    """

    authentication_classes = []
    permission_classes = []

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"}, status=status.HTTP_200_OK)
