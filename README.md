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
