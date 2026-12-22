from django.db import models

from apps.common.datetime_utils import utc_now


class User(models.Model):
    """User model mapped to the 'users' table."""

    email = models.CharField(max_length=255, unique=True, db_index=True)
    password_hash = models.CharField(max_length=255)
    created_at = models.DateTimeField(default=utc_now)

    class Meta:
        db_table = "users"

    def __str__(self) -> str:
        return self.email
