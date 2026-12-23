from django.contrib import admin

from apps.todolist.models import Todolist


@admin.register(Todolist)
class TodolistAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "created_at", "updated_at")
    search_fields = ("title", "user__email")
    list_select_related = ("user",)
    readonly_fields = ("created_at", "updated_at")
