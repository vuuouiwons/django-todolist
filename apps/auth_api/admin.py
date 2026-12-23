from django.contrib import admin

from apps.auth_api.models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("id", "email", "created_at")
    search_fields = ("email",)
    readonly_fields = ("created_at",)
