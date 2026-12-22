from django.db import models

from apps.auth_api.models import User
from apps.common.datetime_utils import utc_now


class Todolist(models.Model):
    """Todolist model mapped to the 'todolists' table."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column="user_id",
        related_name="todolists",
        db_index=True,
    )
    title = models.CharField(max_length=255)
    created_at = models.DateTimeField(default=utc_now)
    updated_at = models.DateTimeField(default=utc_now)

    class Meta:
        db_table = "todolists"
        ordering = ["id"]

    def __str__(self) -> str:
        return self.title
