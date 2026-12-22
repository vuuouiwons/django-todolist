import pytest
from rest_framework.test import APIClient


def _register_and_login(
    client: APIClient,
    email: str,
    password: str,
) -> dict[str, str]:
    register_response = client.post(
        "/api/v1/register",
        data={"email": email, "password": password},
        format="json",
    )
    assert register_response.status_code == 201
    login_response = client.post(
        "/api/v1/login",
        data={"email": email, "password": password},
        format="json",
    )
    assert login_response.status_code == 200
    token = login_response.json()["token"]
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


@pytest.mark.django_db
def test_auth_registration_and_login_flow(api_client: APIClient) -> None:
    # Invalid email and short password -> 400
    response = api_client.post(
        "/api/v1/register",
        data={"email": "bad", "password": "123"},
        format="json",
    )
    assert response.status_code == 400
    assert "error" in response.json()

    # Short password -> 400
    response = api_client.post(
        "/api/v1/register",
        data={"email": "user1@example.com", "password": "123"},
        format="json",
    )
    assert response.status_code == 400
    assert "error" in response.json()

    # Valid registration -> 201
    response = api_client.post(
        "/api/v1/register",
        data={"email": "  USER1@Example.com  ", "password": "password123"},
        format="json",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "User registered successfully"
    assert body["data"]["email"] == "user1@example.com"
    assert "createdAt" in body["data"]
    assert body["data"]["createdAt"].endswith("Z")

    # Duplicate registration -> 409
    response = api_client.post(
        "/api/v1/register",
        data={"email": "user1@example.com", "password": "password123"},
        format="json",
    )
    assert response.status_code == 409
    assert response.json()["error"] == "Email already exists"

    # Invalid login password -> 401
    response = api_client.post(
        "/api/v1/login",
        data={"email": "user1@example.com", "password": "wrongpassword"},
        format="json",
    )
    assert response.status_code == 401
    assert response.json()["error"] == "Invalid credentials"

    # Valid login -> 200 with JWT token
    response = api_client.post(
        "/api/v1/login",
        data={"email": "user1@example.com", "password": "password123"},
        format="json",
    )
    assert response.status_code == 200
    login_body = response.json()
    assert login_body["message"] == "Login successful"
    assert "token" in login_body
    assert login_body["data"]["email"] == "user1@example.com"


@pytest.mark.django_db
def test_authentication_guards(api_client: APIClient) -> None:
    resp = api_client.get("/api/v1/todolist")
    assert resp.status_code == 401
    assert resp.json()["error"] == "Unauthorized / Missing or Invalid JWT Token"

    resp = api_client.get(
        "/api/v1/todolist",
        HTTP_AUTHORIZATION="Token 12345",
    )
    assert resp.status_code == 401
    assert resp.json()["error"] == "Unauthorized / Missing or Invalid JWT Token"

    resp = api_client.get(
        "/api/v1/todolist",
        HTTP_AUTHORIZATION="Bearer not-a-valid-jwt",
    )
    assert resp.status_code == 401
    assert resp.json()["error"] == "Unauthorized / Missing or Invalid JWT Token"


@pytest.mark.django_db
def test_todolist_crud_pagination_and_user_isolation(api_client: APIClient) -> None:
    headers_user1 = _register_and_login(api_client, "user1@example.com", "password123")
    headers_user2 = _register_and_login(api_client, "user2@example.com", "password456")

    # User 1 creates a single todolist
    response = api_client.post(
        "/api/v1/todolist",
        data={"title": "User 1 List"},
        format="json",
        **headers_user1,
    )
    assert response.status_code == 201
    assert response.json()["message"] == "Todolist(s) created successfully"
    user1_list_id = response.json()["data"]["id"]
    assert "userId" in response.json()["data"]
    assert "createdAt" in response.json()["data"]
    assert "updatedAt" in response.json()["data"]

    # User 2 creates a todolist
    response = api_client.post(
        "/api/v1/todolist",
        data={"title": "User 2 List"},
        format="json",
        **headers_user2,
    )
    assert response.status_code == 201

    # User 2 cannot read, update, or delete User 1's todolist
    assert (
        api_client.get(f"/api/v1/todolist/{user1_list_id}", **headers_user2).status_code
        == 404
    )
    assert (
        api_client.patch(
            f"/api/v1/todolist/{user1_list_id}",
            data={"title": "Hacked Title"},
            format="json",
            **headers_user2,
        ).status_code
        == 404
    )
    assert (
        api_client.delete(
            f"/api/v1/todolist/{user1_list_id}",
            **headers_user2,
        ).status_code
        == 404
    )

    # Bulk create via array
    response = api_client.post(
        "/api/v1/todolist",
        data=[{"title": "U1 List B"}, {"title": "U1 List C"}],
        format="json",
        **headers_user1,
    )
    assert response.status_code == 201
    assert len(response.json()["data"]) == 2
    list_b_id = response.json()["data"][0]["id"]
    list_c_id = response.json()["data"][1]["id"]

    # Bulk create via wrapped {items: [...]}
    response = api_client.post(
        "/api/v1/todolist",
        data={"items": [{"title": "U1 List D"}]},
        format="json",
        **headers_user1,
    )
    assert response.status_code == 201
    list_d_id = response.json()["data"][0]["id"]

    # Paginated list (4 total for User 1)
    response = api_client.get(
        "/api/v1/todolist?page=1&limit=2",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json()["pagination"] == {
        "page": 1,
        "limit": 2,
        "totalItems": 4,
        "totalPages": 2,
        "hasNext": True,
        "hasPrev": False,
    }

    # Search filter
    response = api_client.get(
        "/api/v1/todolist?search=List B",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json()["pagination"]["totalItems"] == 1
    assert response.json()["data"][0]["id"] == list_b_id

    # Bulk update with missing ID -> 404 (atomic, nothing updated)
    response = api_client.patch(
        "/api/v1/todolist",
        data=[
            {"id": list_b_id, "title": "New B"},
            {"id": 999999, "title": "Non-existent"},
        ],
        format="json",
        **headers_user1,
    )
    assert response.status_code == 404
    assert (
        api_client.get(f"/api/v1/todolist/{list_b_id}", **headers_user1)
        .json()["data"]["title"]
        == "U1 List B"
    )

    # Successful bulk update
    response = api_client.patch(
        "/api/v1/todolist",
        data=[
            {"id": list_b_id, "title": "Updated B"},
            {"id": list_c_id, "title": "Updated C"},
        ],
        format="json",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Todolist(s) updated successfully"
    assert len(response.json()["data"]) == 2

    # Single update by body ID via PATCH /api/v1/todolist
    response = api_client.patch(
        "/api/v1/todolist",
        data={"id": list_b_id, "title": "Single Patch B"},
        format="json",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Todolist(s) updated successfully"
    assert response.json()["data"]["title"] == "Single Patch B"

    # Single update by ID
    response = api_client.patch(
        f"/api/v1/todolist/{list_b_id}",
        data={"title": "Super B"},
        format="json",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Todolist updated successfully"
    assert response.json()["data"]["title"] == "Super B"

    # Bulk delete
    response = api_client.delete(
        "/api/v1/todolist",
        data={"ids": [list_b_id, list_c_id]},
        format="json",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json() == {
        "message": "Items deleted successfully",
        "deletedCount": 2,
        "requestedIDs": [list_b_id, list_c_id],
    }

    # Single delete by ID
    response = api_client.delete(
        f"/api/v1/todolist/{list_d_id}",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json() == {
        "message": "Todolist deleted successfully",
        "id": list_d_id,
    }
    assert (
        api_client.delete(
            f"/api/v1/todolist/{list_d_id}",
            **headers_user1,
        ).status_code
        == 404
    )

    # Path param id <= 0 or non-int -> 400
    resp_zero = api_client.get("/api/v1/todolist/0", **headers_user1)
    assert resp_zero.status_code == 400
    assert "error" in resp_zero.json()

    resp_neg = api_client.get("/api/v1/todolist/-5", **headers_user1)
    assert resp_neg.status_code == 400
    assert "error" in resp_neg.json()


@pytest.mark.django_db
def test_todo_crud_filtering_and_user_isolation(api_client: APIClient) -> None:
    headers_user1 = _register_and_login(api_client, "todo1@example.com", "password123")
    headers_user2 = _register_and_login(api_client, "todo2@example.com", "password456")

    # Single create
    response = api_client.post(
        "/api/v1/todo",
        data={"message": "U1 Todo 1", "check": False},
        format="json",
        **headers_user1,
    )
    assert response.status_code == 201
    assert response.json()["message"] == "Todo(s) created successfully"
    user1_todo_id = response.json()["data"]["id"]
    assert response.json()["data"]["check"] is False

    # User 2 cannot access User 1's todo
    assert (
        api_client.get(f"/api/v1/todo/{user1_todo_id}", **headers_user2).status_code
        == 404
    )
    assert (
        api_client.patch(
            f"/api/v1/todo/{user1_todo_id}",
            data={"message": "Hacked", "check": True},
            format="json",
            **headers_user2,
        ).status_code
        == 404
    )
    assert (
        api_client.delete(f"/api/v1/todo/{user1_todo_id}", **headers_user2).status_code
        == 404
    )

    # Bulk create
    response = api_client.post(
        "/api/v1/todo",
        data=[
            {"message": "Walk dog", "check": False},
            {"message": "Feed cat", "check": True},
            {"message": "Buy groceries", "check": False},
        ],
        format="json",
        **headers_user1,
    )
    assert response.status_code == 201
    todo_ids = [item["id"] for item in response.json()["data"]]

    # Filter by check=true
    response = api_client.get("/api/v1/todo?check=true", **headers_user1)
    assert response.status_code == 200
    assert response.json()["pagination"]["totalItems"] == 1
    assert response.json()["data"][0]["message"] == "Feed cat"

    # Filter by search
    response = api_client.get("/api/v1/todo?search=dog", **headers_user1)
    assert response.status_code == 200
    assert response.json()["pagination"]["totalItems"] == 1
    assert response.json()["data"][0]["message"] == "Walk dog"

    # Single patch by ID
    response = api_client.patch(
        f"/api/v1/todo/{todo_ids[0]}",
        data={"check": True},
        format="json",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Todo updated successfully"
    assert response.json()["data"]["check"] is True

    # Bulk patch
    response = api_client.patch(
        "/api/v1/todo",
        data=[
            {"id": todo_ids[0], "message": "Walk dog in morning", "check": False},
            {"id": todo_ids[1], "check": False},
        ],
        format="json",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Todo(s) updated successfully"
    assert len(response.json()["data"]) == 2

    # Bulk patch with non-existent ID -> 404
    response = api_client.patch(
        "/api/v1/todo",
        data=[{"id": 999999, "message": "Ghost"}],
        format="json",
        **headers_user1,
    )
    assert response.status_code == 404

    # Single delete
    response = api_client.delete(
        f"/api/v1/todo/{todo_ids[0]}",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json() == {
        "message": "Todo deleted successfully",
        "id": todo_ids[0],
    }

    # Bulk delete
    response = api_client.delete(
        "/api/v1/todo",
        data={"ids": [todo_ids[1], todo_ids[2]]},
        format="json",
        **headers_user1,
    )
    assert response.status_code == 200
    assert response.json() == {
        "message": "Items deleted successfully",
        "deletedCount": 2,
        "requestedIDs": [todo_ids[1], todo_ids[2]],
    }

    # Path param id <= 0 -> 400
    response = api_client.get("/api/v1/todo/0", **headers_user1)
    assert response.status_code == 400
    assert "error" in response.json()

    # OpenAPI / docs routes respond 200
    assert api_client.get("/openapi.json").status_code == 200
    assert api_client.get("/docs").status_code == 200
    assert api_client.get("/redoc").status_code == 200
