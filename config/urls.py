"""URL router for django-todolist.

Every incoming HTTP request enters here after Django middleware and is
dispatched to the matching DRF APIView. Routes intentionally omit trailing
slashes (`APPEND_SLASH = False`) to match fastapi-todolist exactly.
"""

from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.auth_api.views import LoginView, RegisterView
from apps.health.views import HealthView
from apps.todo.views import TodoDetailView, TodoListCreateView
from apps.todolist.views import TodolistDetailView, TodolistListCreateView

# Path `<str:id>` is used instead of `<int:id>` so non-positive or non-numeric
# IDs reach the view and return HTTP 400 rather than Django's default 404.
urlpatterns = [
    # Public liveness probe (no auth)
    path("healthz", HealthView.as_view(), name="healthz"),
    # Django Admin dashboard (uses separate session auth & staff users)
    path("admin", RedirectView.as_view(url="/admin/", permanent=False)),
    path("admin/", admin.site.urls),
    # Public authentication endpoints (issue JWT tokens on login)
    path("api/v1/register", RegisterView.as_view(), name="register"),
    path("api/v1/login", LoginView.as_view(), name="login"),
    # Protected Todolist endpoints (JWTAuthentication runs before view methods)
    path("api/v1/todolist", TodolistListCreateView.as_view(), name="todolist-list"),
    path(
        "api/v1/todolist/<str:id>",
        TodolistDetailView.as_view(),
        name="todolist-detail",
    ),
    # Protected Todo endpoints (JWTAuthentication runs before view methods)
    path("api/v1/todo", TodoListCreateView.as_view(), name="todo-list"),
    path("api/v1/todo/<str:id>", TodoDetailView.as_view(), name="todo-detail"),
    # Generated OpenAPI schema and interactive docs (opt out of global JWT auth)
    path(
        "openapi.json",
        SpectacularAPIView.as_view(authentication_classes=[], permission_classes=[]),
        name="schema",
    ),
    path(
        "docs",
        SpectacularSwaggerView.as_view(
            url_name="schema", authentication_classes=[], permission_classes=[]
        ),
        name="swagger-ui",
    ),
    path(
        "redoc",
        SpectacularRedocView.as_view(
            url_name="schema", authentication_classes=[], permission_classes=[]
        ),
        name="redoc",
    ),
]
