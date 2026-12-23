from django.contrib import admin

from apps.todo.models import Todo


@admin.register(Todo)
class TodoAdmin(admin.ModelAdmin):
    list_display = ("id", "message", "is_checked", "user", "created_at", "updated_at")
    list_filter = ("is_checked",)
    search_fields = ("message", "user__email")
    list_select_related = ("user",)
    readonly_fields = ("created_at", "updated_at")
