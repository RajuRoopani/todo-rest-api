# Todo REST API — Architecture Design

## Overview

A lightweight REST API for managing todo items. Built with FastAPI for clean async routing and Pydantic for automatic request validation. All data stored in-memory with thread-safe mutations. MVP scope: 5 CRUD endpoints, no persistence, no authentication.

## Tech Stack

| Component | Choice | Reason |
|-----------|--------|--------|
| **Web Framework** | FastAPI | Built-in request validation (Pydantic), auto OpenAPI docs, async support |
| **ASGI Server** | uvicorn | Standard FastAPI server, simple to run |
| **Validation** | Pydantic v2 | Request/response schema validation, auto JSON serialization |
| **Testing** | pytest + TestClient | FastAPI-native testing, no external test runner needed |
| **Storage** | In-memory dict | MVP requirement, simple, sufficient for testing/demo |
| **ID Generation** | UUID4 | Unique, collision-free, no database required |
| **Concurrency** | `threading.Lock` | Protects shared todo dict from race conditions in multi-threaded requests |

**Constraints by design:**
- No database → in-memory only (data lost on restart)
- No authentication → all endpoints public
- No pagination → all todos returned in list (OK for MVP)

---

## Data Model

### Todo Entity

```python
{
  "id": "550e8400-e29b-41d4-a716-446655440000",  # UUID4 string
  "title": "Buy groceries",                       # Required, non-empty string, max 200 chars
  "description": "Milk, eggs, bread",             # Optional, max 500 chars
  "completed": false,                             # Boolean, defaults to false
  "created_at": "2025-01-15T10:30:45.123456Z"    # ISO 8601 UTC timestamp
}
```

### In-Memory Storage

```python
todos: dict[str, dict] = {}  # Key: id (UUID4), Value: todo object
id_counter = 0               # Not used; IDs are UUIDs, not sequential
```

**Thread Safety:**
- Single `threading.Lock` protects all mutations to `todos` dict
- Read operations (GET) acquire lock briefly to snapshot state
- Write operations (POST, PUT, DELETE) acquire lock for duration of mutation

**Rationale:** Simple, sufficient for MVP. No async lock needed since we're using sync endpoints with thread-safe standard library.

---

## API Contracts

### 1. Create Todo
**POST /todos**

**Request:**
```json
{
  "title": "Buy groceries",
  "description": "Optional description"
}
```

**Request Schema:**
- `title` (string, required): Non-empty, max 200 characters
- `description` (string, optional): Max 500 characters, defaults to null

**Response: 201 Created**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Buy groceries",
  "description": "Optional description",
  "completed": false,
  "created_at": "2025-01-15T10:30:45.123456Z"
}
```

**Error Responses:**
- **400 Bad Request** — Missing `title`, empty `title`, or validation error
  ```json
  {
    "detail": "Title is required and cannot be empty"
  }
  ```
- **500 Internal Server Error** — Unexpected server issue
  ```json
  {
    "detail": "An unexpected error occurred"
  }
  ```

---

### 2. List All Todos
**GET /todos**

**Request:** (none)

**Response: 200 OK**
```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "Buy groceries",
    "description": "Optional description",
    "completed": false,
    "created_at": "2025-01-15T10:30:45.123456Z"
  },
  {
    "id": "660e8400-e29b-41d4-a716-446655440001",
    "title": "Write report",
    "description": null,
    "completed": true,
    "created_at": "2025-01-14T08:15:30.654321Z"
  }
]
```

**Notes:**
- Returns all todos in storage (no pagination for MVP)
- Empty list `[]` if no todos exist
- Order is insertion order (dict maintains order in Python 3.7+)

---

### 3. Get Single Todo
**GET /todos/{id}**

**Request:** (none, ID in path)

**Response: 200 OK**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Buy groceries",
  "description": "Optional description",
  "completed": false,
  "created_at": "2025-01-15T10:30:45.123456Z"
}
```

**Error Responses:**
- **404 Not Found** — Todo ID does not exist
  ```json
  {
    "detail": "Todo with id 550e8400-e29b-41d4-a716-446655440000 not found"
  }
  ```

---

### 4. Update Todo
**PUT /todos/{id}**

**Request:**
```json
{
  "title": "Buy groceries and cook dinner",
  "description": "Updated description",
  "completed": true
}
```

**Request Schema:**
- `title` (string, optional): If provided, non-empty, max 200 characters
- `description` (string, optional): Max 500 characters
- `completed` (boolean, optional): New completion status

**Behavior:**
- Only provided fields are updated; omitted fields are left unchanged
- At least one field must be provided (title, description, or completed)

**Response: 200 OK**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Buy groceries and cook dinner",
  "description": "Updated description",
  "completed": true,
  "created_at": "2025-01-15T10:30:45.123456Z"
}
```

**Error Responses:**
- **404 Not Found** — Todo ID does not exist
  ```json
  {
    "detail": "Todo with id 550e8400-e29b-41d4-a716-446655440000 not found"
  }
  ```
- **400 Bad Request** — Validation error (empty title, invalid field)
  ```json
  {
    "detail": "Title cannot be empty"
  }
  ```

---

### 5. Delete Todo
**DELETE /todos/{id}**

**Request:** (none, ID in path)

**Response: 204 No Content** (empty body)

**Error Responses:**
- **404 Not Found** — Todo ID does not exist
  ```json
  {
    "detail": "Todo with id 550e8400-e29b-41d4-a716-446655440000 not found"
  }
  ```

---

## Error Handling Contract

All error responses follow this format:

```json
{
  "detail": "Human-readable error message"
}
```

### HTTP Status Codes

| Code | Scenario | Example |
|------|----------|---------|
| **200** | GET success, PUT success | Fetch todo, update fields |
| **201** | POST success (resource created) | New todo created |
| **204** | DELETE success (no body) | Todo deleted |
| **400** | Client validation error | Empty title, invalid JSON, extra fields |
| **404** | Resource not found | Todo ID doesn't exist |
| **500** | Server error | Unexpected exception during processing |

### Validation Rules

**On Creation (POST /todos):**
- `title` is required
- `title` must be non-empty string (len > 0)
- `title` max 200 characters
- `description` optional, max 500 characters
- Reject extra fields in JSON (strict schema)

**On Update (PUT /todos/{id}):**
- `title` optional but if provided: non-empty, max 200 chars
- `description` optional, max 500 chars
- `completed` optional, must be boolean
- At least one field must be present
- Reject extra fields in JSON (strict schema)

---

## Project Structure

```
/workspace/
├── todo_app/
│   ├── main.py                 # FastAPI app, all endpoints and models
│   ├── ARCHITECTURE.md         # This file
│   ├── test_main.py            # pytest tests (written by sr_dev_2)
│   ├── requirements.txt         # Python dependencies
│   └── README.md               # Quick start guide (written by sr_dev_2)
```

### main.py Structure

```python
# Imports and Pydantic models
from fastapi import FastAPI
from pydantic import BaseModel

class TodoCreate(BaseModel):
    title: str
    description: str | None = None

class TodoUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    completed: bool | None = None

class Todo(BaseModel):
    id: str
    title: str
    description: str | None
    completed: bool
    created_at: str

# Storage
todos: dict[str, dict] = {}
todos_lock = threading.Lock()

# FastAPI app initialization
app = FastAPI(title="Todo API", version="1.0")

# Endpoints
@app.post("/todos", status_code=201, response_model=Todo)
def create_todo(todo: TodoCreate) -> dict: ...

@app.get("/todos", response_model=list[Todo])
def list_todos() -> list[dict]: ...

@app.get("/todos/{id}", response_model=Todo)
def get_todo(id: str) -> dict: ...

@app.put("/todos/{id}", response_model=Todo)
def update_todo(id: str, todo: TodoUpdate) -> dict: ...

@app.delete("/todos/{id}", status_code=204)
def delete_todo(id: str) -> None: ...
```

**Key design:**
- All endpoints in single file for MVP simplicity
- Pydantic models for automatic validation + serialization
- Lock pattern: acquire, mutate, release
- Explicit 404 checks before mutation (fail fast)

---

## Non-Functional Considerations

### Security
- **No authentication** — MVP public API, safe for demo/testing only
- **Input validation** — Pydantic enforces field types, lengths
- **String limits** — `title` max 200, `description` max 500 chars prevent abuse
- **No code injection** — All inputs validated as simple strings, no dynamic SQL/code

**Future (not in MVP):**
- API key or JWT authentication
- Rate limiting
- HTTPS enforcement

### Performance
- **In-memory storage** — O(1) lookups by ID, O(n) list all (acceptable for MVP)
- **No N+1 queries** — No database, no query optimization needed
- **Lock contention** — Single lock is fine for MVP. At ~100+ concurrent writes, consider lock-free queue or proper DB
- **Response size** — No pagination, but acceptable for ~100 todos max

### Scalability
- **Not horizontally scalable** — In-memory dict is local, doesn't sync across instances
- **Shared-nothing design** — Would require external store (Redis, database) for multi-instance
- **Stateless endpoints** — Easy to add persistence layer later without major refactoring

**Migration path to production:**
1. Swap in-memory dict for SQLite (no DB setup)
2. Replace `threading.Lock` with SQLAlchemy transactions
3. Add async endpoints and proper connection pooling

### Reliability
- **Data loss on restart** — In-memory storage, acceptable for MVP
- **No error logging** — FastAPI logs HTTP requests by default; add structured logging if needed
- **Exception handling** — All endpoints catch validation errors and server errors

---

## Development Workflow

### 1. Setup (Sr Dev 1)
```bash
cd /workspace/todo_app
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Run Server
```bash
uvicorn main:app --reload
```

Swagger UI: http://localhost:8000/docs

### 3. Test Endpoint
```bash
curl -X POST http://localhost:8000/todos \
  -H "Content-Type: application/json" \
  -d '{"title": "Test todo"}'
```

### 4. Run Tests (Sr Dev 2)
```bash
pytest test_main.py -v
```

---

## Decisions & Rationale

### Why single file (main.py) for MVP?
- Lines of code: ~200-250 (well below 500-line threshold)
- No complex module dependencies
- Easier onboarding for team than multiple files
- **Clear exit:** When adding logging, separate routes, or middleware → split into modules

### Why UUID4 instead of auto-increment?
- No database required (no SEQUENCE)
- Unique without coordination
- Production-ready (handles distributed scenarios)

### Why threading.Lock over asyncio.Lock?
- Endpoints are sync (not async def)
- Lock behavior is simpler and more predictable
- Sufficient for MVP concurrency level

### Why Pydantic for validation?
- FastAPI native — minimal boilerplate
- Automatic error messages (400 responses)
- Type hints = self-documenting code

### Why reject extra fields in request JSON?
- Prevents silent typos (user typos `titlee` → caught, not ignored)
- Clear API contract

---

## Future Extensions (Out of Scope)

If this grows beyond MVP:
1. **Database** — Add SQLAlchemy + SQLite (or Postgres)
2. **Categories/Tags** — Foreign keys, many-to-many relationships
3. **Deadlines** — Due date field, sorting by due_date
4. **Sharing** — User model, todo ownership, sharing permissions
5. **Async endpoints** — `async def` routes + proper async middleware
6. **Pagination** — Limit/offset or cursor-based pagination
7. **Search** — Full-text search by title/description
8. **Soft deletes** — Recover deleted todos (archived field)

---

## Acceptance Criteria Mapping

| AC | Responsibility | Status |
|----|---|---|
| API schema with 5 endpoints | This document, sections "API Contracts" | ✓ |
| Todo data model defined | Section "Data Model" | ✓ |
| In-memory storage strategy | Section "In-Memory Storage" | ✓ |
| Error handling contract | Section "Error Handling Contract" | ✓ |
| Project structure | Section "Project Structure" | ✓ |
| Tech stack confirmation | Section "Tech Stack" | ✓ |

---

## Next Steps

1. **Sr Dev 1:** Implement `main.py` using this spec
2. **Sr Dev 2:** Write `test_main.py` covering all 5 endpoints + error cases
3. **All:** Review and iterate if edge cases emerge during development
