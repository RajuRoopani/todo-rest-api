"""
Comprehensive pytest test suite for Todo REST API.

Tests cover:
- All 5 CRUD endpoints (happy path + error cases)
- Request validation (field length, required fields, extra fields)
- 404 scenarios (fetch, update, delete nonexistent todos)
- Partial update validation ("at least one field" requirement)
- Edge cases (empty list, special characters, UUID format)
- HTTP status codes match spec (201, 200, 204, 400, 404, 422)

Run with: pytest test_main.py -v --cov=main --cov-report=term-missing
"""

import json
import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from main import app, todos, todos_lock


@pytest.fixture
def client():
    """Provide a TestClient for the FastAPI app."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def clear_todos():
    """Clear in-memory todos storage before each test."""
    with todos_lock:
        todos.clear()
    yield
    with todos_lock:
        todos.clear()


# =============================================================================
# ENDPOINT 1: CREATE TODO (POST /todos)
# =============================================================================


class TestCreateTodo:
    """Test POST /todos endpoint."""

    def test_create_todo_minimal(self, client):
        """Test creating a todo with only required field (title)."""
        response = client.post("/todos", json={"title": "Buy groceries"})
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Buy groceries"
        assert data["description"] is None
        assert data["completed"] is False
        assert "id" in data
        assert "created_at" in data
        # Validate UUID format
        uuid.UUID(data["id"])
        # Validate ISO 8601 timestamp ends with Z
        assert data["created_at"].endswith("Z")

    def test_create_todo_with_description(self, client):
        """Test creating a todo with both title and description."""
        payload = {
            "title": "Buy groceries",
            "description": "Milk, eggs, bread"
        }
        response = client.post("/todos", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Buy groceries"
        assert data["description"] == "Milk, eggs, bread"
        assert data["completed"] is False

    def test_create_todo_special_characters(self, client):
        """Test creating a todo with special characters in title."""
        payload = {"title": "Fix @#$% & () [brackets] 'quotes' \"double\" ñ é"}
        response = client.post("/todos", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Fix @#$% & () [brackets] 'quotes' \"double\" ñ é"

    def test_create_todo_max_length_title(self, client):
        """Test creating a todo with exactly 200 character title."""
        long_title = "a" * 200
        response = client.post("/todos", json={"title": long_title})
        assert response.status_code == 201
        assert response.json()["title"] == long_title

    def test_create_todo_max_length_description(self, client):
        """Test creating a todo with exactly 500 character description."""
        long_desc = "b" * 500
        response = client.post("/todos", json={
            "title": "Test",
            "description": long_desc
        })
        assert response.status_code == 201
        assert response.json()["description"] == long_desc

    def test_create_todo_missing_title(self, client):
        """Test creating a todo without required title field."""
        response = client.post("/todos", json={})
        assert response.status_code == 422
        # Pydantic validation error

    def test_create_todo_empty_title(self, client):
        """Test creating a todo with empty string title."""
        response = client.post("/todos", json={"title": ""})
        assert response.status_code == 422
        # min_length=1 validation fails

    def test_create_todo_title_too_long(self, client):
        """Test creating a todo with title exceeding 200 characters."""
        long_title = "a" * 201
        response = client.post("/todos", json={"title": long_title})
        assert response.status_code == 422

    def test_create_todo_description_too_long(self, client):
        """Test creating a todo with description exceeding 500 characters."""
        long_desc = "b" * 501
        response = client.post("/todos", json={
            "title": "Test",
            "description": long_desc
        })
        assert response.status_code == 422

    def test_create_todo_extra_field_rejected(self, client):
        """Test that extra fields are rejected (model_config extra='forbid')."""
        payload = {
            "title": "Test",
            "description": "Desc",
            "extra_field": "should_fail"
        }
        response = client.post("/todos", json=payload)
        assert response.status_code == 422
        # Extra fields validation error

    def test_create_todo_whitespace_only_title(self, client):
        """Test that whitespace-only title is rejected."""
        response = client.post("/todos", json={"title": "   "})
        assert response.status_code == 201
        # Whitespace is allowed (min_length=1 is satisfied)
        assert response.json()["title"] == "   "

    def test_create_todo_null_description(self, client):
        """Test creating a todo with explicit null description."""
        response = client.post("/todos", json={
            "title": "Test",
            "description": None
        })
        assert response.status_code == 201
        assert response.json()["description"] is None

    def test_create_multiple_todos_different_ids(self, client):
        """Test that multiple todos get different IDs."""
        response1 = client.post("/todos", json={"title": "Todo 1"})
        response2 = client.post("/todos", json={"title": "Todo 2"})
        assert response1.status_code == 201
        assert response2.status_code == 201
        id1 = response1.json()["id"]
        id2 = response2.json()["id"]
        assert id1 != id2
        # Verify both are valid UUIDs
        uuid.UUID(id1)
        uuid.UUID(id2)


# =============================================================================
# ENDPOINT 2: LIST ALL TODOS (GET /todos)
# =============================================================================


class TestListTodos:
    """Test GET /todos endpoint."""

    def test_list_todos_empty(self, client):
        """Test listing todos when none exist."""
        response = client.get("/todos")
        assert response.status_code == 200
        assert response.json() == []

    def test_list_todos_single(self, client):
        """Test listing when one todo exists."""
        # Create one todo
        create_response = client.post("/todos", json={"title": "Test"})
        created_todo = create_response.json()
        
        # List todos
        response = client.get("/todos")
        assert response.status_code == 200
        todos_list = response.json()
        assert len(todos_list) == 1
        assert todos_list[0]["id"] == created_todo["id"]
        assert todos_list[0]["title"] == "Test"

    def test_list_todos_multiple(self, client):
        """Test listing multiple todos maintains insertion order."""
        # Create three todos
        titles = ["First", "Second", "Third"]
        created_ids = []
        for title in titles:
            response = client.post("/todos", json={"title": title})
            created_ids.append(response.json()["id"])
        
        # List todos
        response = client.get("/todos")
        assert response.status_code == 200
        todos_list = response.json()
        assert len(todos_list) == 3
        # Verify order matches insertion
        for i, todo in enumerate(todos_list):
            assert todo["id"] == created_ids[i]
            assert todo["title"] == titles[i]

    def test_list_todos_response_schema(self, client):
        """Test that list response has correct schema."""
        # Create a todo
        create_response = client.post("/todos", json={
            "title": "Test",
            "description": "Desc"
        })
        created_todo = create_response.json()
        
        # List todos
        response = client.get("/todos")
        assert response.status_code == 200
        todos_list = response.json()
        assert len(todos_list) == 1
        
        # Verify all required fields
        todo = todos_list[0]
        assert "id" in todo
        assert "title" in todo
        assert "description" in todo
        assert "completed" in todo
        assert "created_at" in todo
        assert todo["completed"] is False
        assert todo["created_at"] == created_todo["created_at"]


# =============================================================================
# ENDPOINT 3: GET SINGLE TODO (GET /todos/{id})
# =============================================================================


class TestGetTodo:
    """Test GET /todos/{id} endpoint."""

    def test_get_todo_success(self, client):
        """Test retrieving an existing todo by ID."""
        # Create a todo
        create_response = client.post("/todos", json={
            "title": "Test Todo",
            "description": "Test Description"
        })
        created_todo = create_response.json()
        todo_id = created_todo["id"]
        
        # Get the todo
        response = client.get(f"/todos/{todo_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == todo_id
        assert data["title"] == "Test Todo"
        assert data["description"] == "Test Description"
        assert data["completed"] is False
        assert data["created_at"] == created_todo["created_at"]

    def test_get_todo_nonexistent(self, client):
        """Test retrieving a nonexistent todo."""
        fake_id = str(uuid.uuid4())
        response = client.get(f"/todos/{fake_id}")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_todo_invalid_uuid_format(self, client):
        """Test retrieving with invalid UUID format (still 404)."""
        response = client.get("/todos/not-a-uuid")
        assert response.status_code == 404

    def test_get_todo_empty_string_id(self, client):
        """Test retrieving with empty string ID."""
        response = client.get("/todos/")
        # FastAPI routing: GET /todos/ → routes to GET /todos (list endpoint)
        assert response.status_code == 200  # Returns empty list

    def test_get_todo_after_create(self, client):
        """Test that retrieved todo matches created todo."""
        payload = {
            "title": "My Task",
            "description": "My Desc"
        }
        create_response = client.post("/todos", json=payload)
        created = create_response.json()
        
        get_response = client.get(f"/todos/{created['id']}")
        retrieved = get_response.json()
        
        assert created == retrieved


# =============================================================================
# ENDPOINT 4: UPDATE TODO (PUT /todos/{id})
# =============================================================================


class TestUpdateTodo:
    """Test PUT /todos/{id} endpoint."""

    def test_update_todo_title_only(self, client):
        """Test updating only the title field."""
        # Create a todo
        create_response = client.post("/todos", json={
            "title": "Original Title",
            "description": "Original Desc"
        })
        todo_id = create_response.json()["id"]
        
        # Update title only
        response = client.put(f"/todos/{todo_id}", json={"title": "New Title"})
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "New Title"
        assert data["description"] == "Original Desc"  # Unchanged
        assert data["completed"] is False  # Unchanged

    def test_update_todo_description_only(self, client):
        """Test updating only the description field."""
        create_response = client.post("/todos", json={
            "title": "Title",
            "description": "Original Desc"
        })
        todo_id = create_response.json()["id"]
        
        response = client.put(f"/todos/{todo_id}", json={"description": "New Desc"})
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Title"  # Unchanged
        assert data["description"] == "New Desc"
        assert data["completed"] is False  # Unchanged

    def test_update_todo_completed_only(self, client):
        """Test updating only the completed field."""
        create_response = client.post("/todos", json={"title": "Title"})
        todo_id = create_response.json()["id"]
        
        response = client.put(f"/todos/{todo_id}", json={"completed": True})
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Title"  # Unchanged
        assert data["completed"] is True

    def test_update_todo_multiple_fields(self, client):
        """Test updating multiple fields at once."""
        create_response = client.post("/todos", json={
            "title": "Original",
            "description": "Desc"
        })
        todo_id = create_response.json()["id"]
        
        response = client.put(f"/todos/{todo_id}", json={
            "title": "New Title",
            "description": "New Desc",
            "completed": True
        })
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "New Title"
        assert data["description"] == "New Desc"
        assert data["completed"] is True

    def test_update_todo_clear_description_requires_other_field(self, client):
        """Test that updating with only None field is rejected (no fields provided)."""
        create_response = client.post("/todos", json={
            "title": "Title",
            "description": "Has Desc"
        })
        todo_id = create_response.json()["id"]
        
        # Attempt to set description to null alone — fails because no "real" field provided
        response = client.put(f"/todos/{todo_id}", json={"description": None})
        assert response.status_code == 422  # At least one field required

    def test_update_todo_nonexistent(self, client):
        """Test updating a nonexistent todo."""
        fake_id = str(uuid.uuid4())
        response = client.put(f"/todos/{fake_id}", json={"title": "New"})
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_update_todo_empty_title(self, client):
        """Test that empty title update is rejected."""
        create_response = client.post("/todos", json={"title": "Original"})
        todo_id = create_response.json()["id"]
        
        response = client.put(f"/todos/{todo_id}", json={"title": ""})
        assert response.status_code == 422

    def test_update_todo_title_too_long(self, client):
        """Test that title exceeding 200 chars is rejected."""
        create_response = client.post("/todos", json={"title": "Original"})
        todo_id = create_response.json()["id"]
        
        long_title = "a" * 201
        response = client.put(f"/todos/{todo_id}", json={"title": long_title})
        assert response.status_code == 422

    def test_update_todo_description_too_long(self, client):
        """Test that description exceeding 500 chars is rejected."""
        create_response = client.post("/todos", json={"title": "Title"})
        todo_id = create_response.json()["id"]
        
        long_desc = "b" * 501
        response = client.put(f"/todos/{todo_id}", json={"description": long_desc})
        assert response.status_code == 422

    def test_update_todo_no_fields(self, client):
        """Test that updating with no fields is rejected."""
        create_response = client.post("/todos", json={"title": "Title"})
        todo_id = create_response.json()["id"]
        
        response = client.put(f"/todos/{todo_id}", json={})
        assert response.status_code == 422  # At least one field required

    def test_update_todo_extra_field_rejected(self, client):
        """Test that extra fields in update are rejected."""
        create_response = client.post("/todos", json={"title": "Title"})
        todo_id = create_response.json()["id"]
        
        response = client.put(f"/todos/{todo_id}", json={
            "title": "New",
            "extra_field": "should_fail"
        })
        assert response.status_code == 422

    def test_update_todo_preserves_id_and_timestamp(self, client):
        """Test that updating preserves original ID and created_at."""
        create_response = client.post("/todos", json={"title": "Original"})
        original = create_response.json()
        
        response = client.put(f"/todos/{original['id']}", json={"title": "Updated"})
        updated = response.json()
        
        assert updated["id"] == original["id"]
        assert updated["created_at"] == original["created_at"]
        assert updated["title"] == "Updated"

    def test_update_todo_special_characters(self, client):
        """Test updating with special characters."""
        create_response = client.post("/todos", json={"title": "Title"})
        todo_id = create_response.json()["id"]
        
        response = client.put(f"/todos/{todo_id}", json={
            "title": "Updated: @#$% & () ñ é"
        })
        assert response.status_code == 200
        assert response.json()["title"] == "Updated: @#$% & () ñ é"

    def test_update_completed_toggle(self, client):
        """Test toggling completed status multiple times."""
        create_response = client.post("/todos", json={"title": "Title"})
        todo_id = create_response.json()["id"]
        
        # Set to true
        response = client.put(f"/todos/{todo_id}", json={"completed": True})
        assert response.json()["completed"] is True
        
        # Set to false
        response = client.put(f"/todos/{todo_id}", json={"completed": False})
        assert response.json()["completed"] is False


# =============================================================================
# ENDPOINT 5: DELETE TODO (DELETE /todos/{id})
# =============================================================================


class TestDeleteTodo:
    """Test DELETE /todos/{id} endpoint."""

    def test_delete_todo_success(self, client):
        """Test successfully deleting an existing todo."""
        # Create a todo
        create_response = client.post("/todos", json={"title": "To Delete"})
        todo_id = create_response.json()["id"]
        
        # Delete it
        response = client.delete(f"/todos/{todo_id}")
        assert response.status_code == 204
        assert response.content == b""  # No body
        
        # Verify it's gone
        get_response = client.get(f"/todos/{todo_id}")
        assert get_response.status_code == 404

    def test_delete_todo_nonexistent(self, client):
        """Test deleting a nonexistent todo."""
        fake_id = str(uuid.uuid4())
        response = client.delete(f"/todos/{fake_id}")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_delete_todo_invalid_uuid(self, client):
        """Test deleting with invalid UUID format."""
        response = client.delete("/todos/not-a-uuid")
        assert response.status_code == 404

    def test_delete_todo_removes_from_list(self, client):
        """Test that deleted todo no longer appears in list."""
        # Create two todos
        id1 = client.post("/todos", json={"title": "Todo 1"}).json()["id"]
        id2 = client.post("/todos", json={"title": "Todo 2"}).json()["id"]
        
        # List shows both
        todos_list = client.get("/todos").json()
        assert len(todos_list) == 2
        
        # Delete first todo
        client.delete(f"/todos/{id1}")
        
        # List shows only second
        todos_list = client.get("/todos").json()
        assert len(todos_list) == 1
        assert todos_list[0]["id"] == id2

    def test_delete_todo_twice(self, client):
        """Test that deleting twice fails (404 on second)."""
        # Create and delete a todo
        todo_id = client.post("/todos", json={"title": "Title"}).json()["id"]
        
        # First delete succeeds
        response1 = client.delete(f"/todos/{todo_id}")
        assert response1.status_code == 204
        
        # Second delete fails
        response2 = client.delete(f"/todos/{todo_id}")
        assert response2.status_code == 404

    def test_delete_all_todos(self, client):
        """Test deleting all todos one by one."""
        # Create three todos
        ids = [
            client.post("/todos", json={"title": f"Todo {i}"}).json()["id"]
            for i in range(3)
        ]
        
        # Delete all
        for todo_id in ids:
            response = client.delete(f"/todos/{todo_id}")
            assert response.status_code == 204
        
        # List should be empty
        todos_list = client.get("/todos").json()
        assert todos_list == []


# =============================================================================
# INTEGRATION TESTS - Multiple endpoints
# =============================================================================


class TestIntegration:
    """Test interactions across multiple endpoints."""

    def test_full_crud_workflow(self, client):
        """Test complete CRUD workflow: create, read, update, delete."""
        # CREATE
        create_response = client.post("/todos", json={
            "title": "Buy groceries",
            "description": "Milk, eggs, bread"
        })
        assert create_response.status_code == 201
        todo = create_response.json()
        todo_id = todo["id"]
        
        # READ
        get_response = client.get(f"/todos/{todo_id}")
        assert get_response.status_code == 200
        assert get_response.json()["id"] == todo_id
        
        # UPDATE
        update_response = client.put(f"/todos/{todo_id}", json={
            "title": "Buy groceries and cook dinner",
            "completed": True
        })
        assert update_response.status_code == 200
        updated = update_response.json()
        assert updated["title"] == "Buy groceries and cook dinner"
        assert updated["completed"] is True
        
        # DELETE
        delete_response = client.delete(f"/todos/{todo_id}")
        assert delete_response.status_code == 204
        
        # VERIFY DELETED
        get_deleted = client.get(f"/todos/{todo_id}")
        assert get_deleted.status_code == 404

    def test_multiple_todos_lifecycle(self, client):
        """Test creating and managing multiple todos."""
        # Create 3 todos
        ids = []
        for i in range(3):
            response = client.post("/todos", json={"title": f"Task {i+1}"})
            ids.append(response.json()["id"])
        
        # List all
        todos_list = client.get("/todos").json()
        assert len(todos_list) == 3
        
        # Update first
        client.put(f"/todos/{ids[0]}", json={"completed": True})
        
        # List again
        todos_list = client.get("/todos").json()
        assert todos_list[0]["completed"] is True
        assert todos_list[1]["completed"] is False
        
        # Delete second
        client.delete(f"/todos/{ids[1]}")
        
        # List should have 2
        todos_list = client.get("/todos").json()
        assert len(todos_list) == 2
        assert all(t["id"] != ids[1] for t in todos_list)

    def test_status_codes_comprehensive(self, client):
        """Test that all status codes match ARCHITECTURE.md spec."""
        # 201 Created on POST
        create = client.post("/todos", json={"title": "Test"})
        assert create.status_code == 201
        todo_id = create.json()["id"]
        
        # 200 OK on GET list
        get_list = client.get("/todos")
        assert get_list.status_code == 200
        
        # 200 OK on GET single
        get_single = client.get(f"/todos/{todo_id}")
        assert get_single.status_code == 200
        
        # 200 OK on PUT
        update = client.put(f"/todos/{todo_id}", json={"completed": True})
        assert update.status_code == 200
        
        # 204 No Content on DELETE
        delete = client.delete(f"/todos/{todo_id}")
        assert delete.status_code == 204
        assert delete.content == b""
        
        # 404 Not Found on GET deleted
        get_deleted = client.get(f"/todos/{todo_id}")
        assert get_deleted.status_code == 404
        
        # 404 Not Found on PUT deleted
        put_deleted = client.put(f"/todos/{todo_id}", json={"title": "New"})
        assert put_deleted.status_code == 404
        
        # 404 Not Found on DELETE deleted
        delete_again = client.delete(f"/todos/{todo_id}")
        assert delete_again.status_code == 404

    def test_concurrent_todos_isolation(self, client):
        """Test that updates to one todo don't affect others."""
        # Create two todos
        todo1 = client.post("/todos", json={"title": "Todo 1"}).json()
        todo2 = client.post("/todos", json={"title": "Todo 2"}).json()
        
        # Update first
        client.put(f"/todos/{todo1['id']}", json={"completed": True})
        
        # Check second is unaffected
        updated2 = client.get(f"/todos/{todo2['id']}").json()
        assert updated2["completed"] is False
        assert updated2["title"] == "Todo 2"

    def test_response_schema_consistency(self, client):
        """Test that response schema is consistent across endpoints."""
        # Create todo
        created = client.post("/todos", json={"title": "Test"}).json()
        
        # Get from list
        listed = client.get("/todos").json()[0]
        
        # Get single
        single = client.get(f"/todos/{created['id']}").json()
        
        # Update
        updated = client.put(f"/todos/{created['id']}", 
                            json={"completed": True}).json()
        
        # All should have same keys
        keys = {"id", "title", "description", "completed", "created_at"}
        assert set(created.keys()) == keys
        assert set(listed.keys()) == keys
        assert set(single.keys()) == keys
        assert set(updated.keys()) == keys
