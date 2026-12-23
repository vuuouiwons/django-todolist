from django.db import models

from apps.auth_api.models import User
from apps.common.datetime_utils import utc_now


class Todo(models.Model):
    """Todo item model mapped to the 'todos' table."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column="user_id",
        related_name="todos",
        db_index=True,
    )
    message = models.CharField(max_length=500)
    # Named `is_checked` in Python because Django models reserve `.check()` for
    # system checks, while `db_column="check"` keeps the SQL column unchanged.
    is_checked = models.BooleanField(default=False, db_column="check")
    created_at = models.DateTimeField(default=utc_now)
    updated_at = models.DateTimeField(default=utc_now)

    class Meta:
        db_table = "todos"
        ordering = ["id"]

    def __str__(self) -> str:
        return self.message
