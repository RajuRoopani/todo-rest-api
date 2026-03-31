"""
Todo REST API - FastAPI application with in-memory storage.

5 CRUD endpoints:
- POST /todos (201 Created)
- GET /todos (200 OK - list all)
- GET /todos/{id} (200 OK - get one, 404 Not Found)
- PUT /todos/{id} (200 OK - update, 404 Not Found)
- DELETE /todos/{id} (204 No Content, 404 Not Found)

Thread-safe in-memory storage with UUID4 IDs.
"""

import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator


# =============================================================================
# Pydantic Models - Request/Response Schemas
# =============================================================================


class TodoCreate(BaseModel):
    """Request schema for creating a new todo."""

    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=500)

    model_config = {"extra": "forbid"}  # Reject extra fields


class TodoUpdate(BaseModel):
    """Request schema for updating an existing todo."""

    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=500)
    completed: Optional[bool] = None

    model_config = {"extra": "forbid"}  # Reject extra fields

    @field_validator("title", "description", "completed", mode="before")
    @classmethod
    def check_at_least_one_field(cls, v: object) -> object:
        """Ensure at least one field is provided in PUT request."""
        # This validator is called for each field. We check in __init__ instead.
        return v

    def __init__(self, **data):
        """Validate that at least one field is provided."""
        super().__init__(**data)
        if not any(
            getattr(self, field) is not None
            for field in ["title", "description", "completed"]
        ):
            raise ValueError("At least one field (title, description, completed) must be provided")


class Todo(BaseModel):
    """Response schema for a todo item."""

    id: str
    title: str
    description: Optional[str]
    completed: bool
    created_at: str


# =============================================================================
# In-Memory Storage and Thread Safety
# =============================================================================

todos: dict[str, dict] = {}
todos_lock = threading.Lock()


def _generate_iso8601_timestamp() -> str:
    """Generate current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _create_todo_dict(title: str, description: Optional[str]) -> dict:
    """Create a new todo dictionary with UUID4 ID and timestamp."""
    return {
        "id": str(uuid.uuid4()),
        "title": title,
        "description": description,
        "completed": False,
        "created_at": _generate_iso8601_timestamp(),
    }


# =============================================================================
# FastAPI Application
# =============================================================================

app = FastAPI(title="Todo API", version="1.0", description="A simple todo REST API")


# =============================================================================
# Endpoint 1: Create Todo (POST /todos)
# =============================================================================


@app.post("/todos", status_code=201, response_model=Todo)
def create_todo(todo: TodoCreate) -> dict:
    """
    Create a new todo item.

    **Request:**
    - `title` (required): Non-empty string, max 200 chars
    - `description` (optional): String, max 500 chars

    **Response:** 201 Created with full todo object

    **Errors:**
    - 400: Validation error (empty title, missing required field, extra fields)
    - 500: Unexpected server error
    """
    try:
        with todos_lock:
            new_todo = _create_todo_dict(todo.title, todo.description)
            todos[new_todo["id"]] = new_todo
            return new_todo
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred",
        ) from exc


# =============================================================================
# Endpoint 2: List All Todos (GET /todos)
# =============================================================================


@app.get("/todos", response_model=list[Todo])
def list_todos() -> list[dict]:
    """
    Retrieve all todos.

    **Response:** 200 OK with list of all todos (empty list if none exist)

    **Notes:**
    - Returns todos in insertion order (dict maintains order in Python 3.7+)
    - No pagination for MVP
    """
    try:
        with todos_lock:
            # Return a snapshot to avoid mutation during serialization
            return list(todos.values())
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred",
        ) from exc


# =============================================================================
# Endpoint 3: Get Single Todo (GET /todos/{id})
# =============================================================================


@app.get("/todos/{todo_id}", response_model=Todo)
def get_todo(todo_id: str) -> dict:
    """
    Retrieve a single todo by ID.

    **Path Parameter:**
    - `id`: Todo UUID4

    **Response:** 200 OK with todo object

    **Errors:**
    - 404: Todo not found
    """
    try:
        with todos_lock:
            if todo_id not in todos:
                raise HTTPException(
                    status_code=404,
                    detail=f"Todo with id {todo_id} not found",
                )
            return todos[todo_id]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred",
        ) from exc


# =============================================================================
# Endpoint 4: Update Todo (PUT /todos/{id})
# =============================================================================


@app.put("/todos/{todo_id}", response_model=Todo)
def update_todo(todo_id: str, todo: TodoUpdate) -> dict:
    """
    Update an existing todo.

    **Path Parameter:**
    - `id`: Todo UUID4

    **Request:**
    - `title` (optional): Non-empty string, max 200 chars
    - `description` (optional): String, max 500 chars
    - `completed` (optional): Boolean

    **Behavior:**
    - Only provided fields are updated; omitted fields remain unchanged
    - At least one field must be provided

    **Response:** 200 OK with updated todo object

    **Errors:**
    - 404: Todo not found
    - 400: Validation error (empty title, no fields provided, extra fields)
    """
    try:
        with todos_lock:
            if todo_id not in todos:
                raise HTTPException(
                    status_code=404,
                    detail=f"Todo with id {todo_id} not found",
                )

            existing_todo = todos[todo_id]

            # Update only provided fields
            if todo.title is not None:
                existing_todo["title"] = todo.title
            if todo.description is not None:
                existing_todo["description"] = todo.description
            if todo.completed is not None:
                existing_todo["completed"] = todo.completed

            return existing_todo
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred",
        ) from exc


# =============================================================================
# Endpoint 5: Delete Todo (DELETE /todos/{id})
# =============================================================================


@app.delete("/todos/{todo_id}", status_code=204)
def delete_todo(todo_id: str) -> None:
    """
    Delete a todo by ID.

    **Path Parameter:**
    - `id`: Todo UUID4

    **Response:** 204 No Content (empty body)

    **Errors:**
    - 404: Todo not found
    """
    try:
        with todos_lock:
            if todo_id not in todos:
                raise HTTPException(
                    status_code=404,
                    detail=f"Todo with id {todo_id} not found",
                )
            del todos[todo_id]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred",
        ) from exc
