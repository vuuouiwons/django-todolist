# Django Todolist Backend

RESTful API for managing users, todolists, and todo items built with **Django** and **Django REST Framework**, implementing exact endpoint and payload contract parity with `fastapi-todolist`.

## Architecture

```text
config/
├── settings.py      # Django & DRF settings, JWT config, SQLite DB
├── urls.py          # Exact routes (no trailing slashes) + Swagger/ReDoc
├── wsgi.py
└── asgi.py
apps/
├── common/          # Exceptions, pagination helpers, JWT/bcrypt utils, datetime formatting
├── health/          # GET /healthz
├── auth_api/        # User model, JWT auth guard, POST /api/v1/register & /api/v1/login
├── todolist/        # Todolist model, serializers, CRUD views (single & bulk)
└── todo/            # Todo model, serializers, CRUD views (single & bulk)
tests/
├── test_health.py   # Health endpoint tests
└── test_app_e2e.py  # End-to-end API contract tests
```

## How a Request Flows Through This App

If you're coming from FastAPI, Express, or NestJS, Django can feel a little magical at first. The good news is that **every HTTP request follows the exact same linear pipeline**. Here is what happens from the moment a client sends a request to the moment it gets JSON back:

```text
Client (curl / browser / frontend)
   │
   ▼
1. Web Server (runserver in dev / Gunicorn in Docker)
   │  Passes the HTTP request into config/wsgi.py (WSGI entrypoint)
   ▼
2. Django Middleware (config/settings.py -> MIDDLEWARE)
   │  Runs SecurityMiddleware, CommonMiddleware (pre-processing)
   │  Note: APPEND_SLASH = False so /api/v1/todo does NOT redirect to /api/v1/todo/
   ▼
3. URL Router (config/urls.py -> urlpatterns)
   │  Matches the path string (e.g. "api/v1/todo" or "api/v1/todo/<str:id>")
   │  and hands the request to the matching DRF APIView class
   ▼
4. DRF APIView Lifecycle (apps/*/views.py)
   ├─ 4a. Authentication: runs authentication_classes (JWTAuthentication)
   │      Reads Authorization: Bearer <token>, verifies JWT, loads User from DB,
   │      attaches it to request.user. Fails fast with 401 if invalid/missing.
   ├─ 4b. Permissions: runs permission_classes (IsJWTAuthenticated)
   │      Confirms request.user is a real User model instance.
   ├─ 4c. Method Dispatch: calls .get(), .post(), .patch(), or .delete()
   ▼
5. Validation / Serialization (apps/*/serializers.py & apps/common/pagination.py)
   │  Parses request.data (JSON) and query_params (?page=1&limit=10&search=...)
   │  Raises DomainValidationError (400) if shape/types/rules fail.
   ▼
6. Database Layer (Django ORM in apps/*/models.py)
   │  Filters/creates/updates/deletes rows scoped to request.user.id.
   │  Bulk writes are wrapped in transaction.atomic() so partial failures roll back.
   ▼
7. Error Handling (apps/common/exceptions.py -> custom_exception_handler)
   │  If ANY step above raises DomainError or a DRF exception, it is caught here
   │  and converted into a consistent {"error": "..."} JSON response + status code.
   ▼
8. JSON Response
   │  DRF's JSONRenderer serializes the dict returned by Response(...)
   ▼
Client receives HTTP status + JSON body
```

### Concrete Walkthrough: `POST /api/v1/todo`

Imagine a client sends:
```json
POST /api/v1/todo
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: application/json

{"message": "Buy milk", "check": false}
```

1. **Routing** — `config/urls.py` matches `"api/v1/todo"` and invokes `TodoListCreateView.as_view()`.
2. **Auth** — Before `post()` even runs, DRF executes `JWTAuthentication.authenticate()` in `apps/auth_api/authentication.py`:
   - Checks the `Authorization` header starts with `Bearer ` (case-insensitive).
   - Decodes the JWT using `apps/common/security.py` (`JWT_SECRET_KEY` + `JWT_ALGORITHM`).
   - Looks up `User.objects.filter(id=user_id).first()`.
   - If anything is wrong, raises `UnauthorizedError` -> `custom_exception_handler` immediately returns `401 {"error": "Unauthorized / Missing or Invalid JWT Token"}`.
3. **Permission** — `IsJWTAuthenticated.has_permission()` confirms `request.user` is a `User`.
4. **Validation** — `TodoListCreateView.post()` sees a JSON object (a `dict`, not a `list`), validates it with `CreateTodoSerializer`, and strips whitespace from `message`. Blank messages raise `DomainValidationError("Message cannot be empty")` -> `400 {"error": "Message cannot be empty"}`.
5. **Persistence** — `Todo.objects.create(user_id=request.user.id, message="Buy milk", is_checked=False, ...)` inserts a row into the `todos` table.
6. **Serialization** — `serialize_todo(entity)` maps snake_case DB fields (`user_id`, `is_checked`, `created_at`) to the camelCase/contract JSON keys (`userId`, `check`, `createdAt` as ISO 8601 UTC with milliseconds).
7. **Response** — Returns `201 Created`:
   ```json
   {
     "message": "Todo(s) created successfully",
     "data": {
       "id": 1,
       "userId": 1,
       "message": "Buy milk",
       "check": false,
       "createdAt": "2026-12-22T14:30:00.123Z",
       "updatedAt": "2026-12-22T14:30:00.123Z"
     }
   }
   ```

### Concrete Walkthrough: `GET /api/v1/todo?page=1&limit=2&search=milk&check=false`

1. **Auth** — Same `JWTAuthentication` guard sets `request.user`.
2. **Query Parsing** — `parse_pagination_params()` validates `page >= 1` and `1 <= limit <= 100`. `_parse_optional_bool_param()` parses `check` (`true`/`false`/`1`/`0`). Invalid values raise `400 {"error": "..."}`.
3. **Lazy ORM Query** — Django `QuerySet`s are **lazy** (no SQL runs until evaluated):
   - `Todo.objects.filter(user_id=request.user.id)` guarantees user isolation.
   - `.filter(message__icontains="milk")` adds case-insensitive substring matching.
   - `.filter(is_checked=False)` filters on the `check` column.
   - `.count()` executes `SELECT COUNT(*)`, then `.order_by("id")[offset:offset + limit]` executes the paginated `SELECT`.
4. **Response** — Returns `200 OK` with `data` and `pagination` (`page`, `limit`, `totalItems`, `totalPages`, `hasNext`, `hasPrev`).

### Why This Codebase Looks This Way (Key Django Notes)

- **`config/` vs. `apps/`** — In Django, a *project* (`config/`) holds global wiring (`settings.py`, `urls.py`, `wsgi.py`), while *apps* (`apps/health`, `apps/auth_api`, `apps/todolist`, `apps/todo`) are focused feature modules. Notice our auth app is named `auth_api` so it doesn't collide with Django's built-in `django.contrib.auth`.
- **No `APPEND_SLASH`** — Django normally redirects `/api/v1/todo` to `/api/v1/todo/`. We set `APPEND_SLASH = False` in `config/settings.py` so URLs match `fastapi-todolist` verbatim without `301` redirects (which break `POST`/`PATCH`/`DELETE` clients).
- **`<str:id>` instead of `<int:id>`** — Django's built-in `<int:id>` rejects negative numbers with `404`. Using `<str:id>` + `parse_positive_int_id()` lets us return `400 {"error": "path.id: ..."}` for `0`, `-1`, or `"abc"`, matching FastAPI's validation contract.
- **`is_checked` with `db_column="check"`** — Every Django `Model` already has a built-in `.check()` class method used by `manage.py check`. Naming the Python field `is_checked` with `db_column="check"` avoids the collision while keeping the exact SQL column name and JSON field name `"check"`.
- **Atomic bulk writes** — Bulk `POST` and `PATCH` run inside `with transaction.atomic():`. If item #2 in a bulk update doesn't exist or belongs to another user, `EntityNotFoundError` (`404`) is raised and item #1 is automatically rolled back.
- **Consistent error envelope** — `REST_FRAMEWORK["EXCEPTION_HANDLER"]` points to `apps.common.exceptions.custom_exception_handler`, so every error (400, 401, 404, 409) always returns `{"error": "<message>"}`.

### FastAPI ↔ Django Concept Map

| Concept | `fastapi-todolist` | `django-todolist` |
| :--- | :--- | :--- |
| App factory & settings | `src/main.py`, `src/common/config.py` | `config/settings.py`, `config/wsgi.py` |
| Routing | `APIRouter` in `*_controller.py` | `urlpatterns` in `config/urls.py` |
| Request handlers | Controller functions | DRF `APIView` classes in `apps/*/views.py` |
| Validation schemas | Pydantic DTOs (`dto/*.py`) | DRF `Serializer` classes (`serializers.py`) |
| Auth dependency | `Depends(get_current_user)` | `authentication_classes = [JWTAuthentication]` |
| Database ORM | SQLAlchemy 2.0 entities + sessions | Django ORM models (`models.py`) + migrations |
| Exception handling | `@app.exception_handler(...)` | `custom_exception_handler` in `apps/common/exceptions.py` |
| OpenAPI / Swagger | Built-in FastAPI docs | `drf-spectacular` (`/openapi.json`, `/docs`, `/redoc`) |

## Getting Started

### 1. Install Dependencies

```bash
uv sync
```

### 2. Apply Migrations

```bash
uv run python manage.py migrate
```

### 3. Run the Server

```bash
uv run python manage.py runserver 0.0.0.0:8080
```

### Or Run with Docker

```bash
docker compose up --build -d
```

The container runs `manage.py migrate --noinput` automatically on startup, serves the app via `gunicorn` on port `8080`, persists SQLite data in the `sqlite_data` volume (`/app/data/todolist.db`), and checks container health with `curl -f http://127.0.0.1:8080/healthz`.

Interactive API documentation:
- Swagger UI: `http://localhost:8080/docs`
- ReDoc: `http://localhost:8080/redoc`
- OpenAPI Schema: `http://localhost:8080/openapi.json`

## Environment Variables (Optional)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite:///./todolist.db` | SQLite database path |
| `JWT_SECRET_KEY` | `super-secret-key-fastapi-todolist-2026` | Secret key for signing JWT tokens |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | JWT token expiration time in minutes |

## API Endpoints

### Health
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/healthz` | Public | Service liveness check |

### Auth
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/register` | Public | Register a new user |
| `POST` | `/api/v1/login` | Public | Authenticate and obtain a JWT Bearer token |

### Todolist
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/todolist` | Bearer JWT | List todolists with `page`, `limit`, and `search` |
| `POST` | `/api/v1/todolist` | Bearer JWT | Create single or bulk todolists (`obj`, `list`, or `{items: [...]}`) |
| `PATCH` | `/api/v1/todolist` | Bearer JWT | Update single or bulk todolists by ID |
| `DELETE` | `/api/v1/todolist` | Bearer JWT | Bulk delete todolists by IDs |
| `GET` | `/api/v1/todolist/{id}` | Bearer JWT | Get a todolist by ID |
| `PATCH` | `/api/v1/todolist/{id}` | Bearer JWT | Update a todolist title by ID |
| `DELETE` | `/api/v1/todolist/{id}` | Bearer JWT | Delete a todolist by ID |

### Todo
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/todo` | Bearer JWT | List todos with `page`, `limit`, `search`, and `check` |
| `POST` | `/api/v1/todo` | Bearer JWT | Create single or bulk todos (`obj` or `list`) |
| `PATCH` | `/api/v1/todo` | Bearer JWT | Update single or bulk todos by ID |
| `DELETE` | `/api/v1/todo` | Bearer JWT | Bulk delete todos by IDs |
| `GET` | `/api/v1/todo/{id}` | Bearer JWT | Get a todo by ID |
| `PATCH` | `/api/v1/todo/{id}` | Bearer JWT | Update a todo by ID |
| `DELETE` | `/api/v1/todo/{id}` | Bearer JWT | Delete a todo by ID |

## Running Tests

```bash
uv run pytest -v
```
