"""URL configuration for django-todolist project.

Routes intentionally omit trailing slashes to match fastapi-todolist exactly.
"""

from django.urls import path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.auth_api.views import LoginView, RegisterView
from apps.health.views import HealthView
from apps.todo.views import TodoDetailView, TodoListCreateView
from apps.todolist.views import TodolistDetailView, TodolistListCreateView

urlpatterns = [
    # Health
    path("healthz", HealthView.as_view(), name="healthz"),
    # Auth
    path("api/v1/register", RegisterView.as_view(), name="register"),
    path("api/v1/login", LoginView.as_view(), name="login"),
    # Todolist
    path("api/v1/todolist", TodolistListCreateView.as_view(), name="todolist-list"),
    path(
        "api/v1/todolist/<str:id>",
        TodolistDetailView.as_view(),
        name="todolist-detail",
    ),
    # Todo
    path("api/v1/todo", TodoListCreateView.as_view(), name="todo-list"),
    path("api/v1/todo/<str:id>", TodoDetailView.as_view(), name="todo-detail"),
    # OpenAPI / Swagger / ReDoc
    path("openapi.json", SpectacularAPIView.as_view(), name="schema"),
    path("docs", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("redoc", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
