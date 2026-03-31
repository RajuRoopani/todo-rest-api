# Todo REST API

A lightweight, production-grade REST API for managing todo items. Built with **FastAPI** for clean async routing and **Pydantic** for automatic request validation. All data stored in-memory with thread-safe mutations.

**MVP scope:** 5 CRUD endpoints, no persistence, no authentication.

---

## Quick Start

### 1. Install Dependencies

```bash
cd /workspace/todo_app
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run the Server

```bash
uvicorn main:app --reload
```

The server starts on `http://localhost:8000`.

### 3. Access Interactive API Docs

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

Use Swagger UI to test endpoints directly without curl or Postman.

### 4. Run Tests

```bash
pytest test_main.py -v
```

Or with coverage:

```bash
pytest test_main.py -v --cov=main --cov-report=term-missing
```

---

## API Endpoints

All endpoints return JSON. Timestamps are ISO 8601 UTC format.

### 1. Create Todo
**`POST /todos`** — Create a new todo item.

**Status Code:** `201 Created`

**Request:**
```json
{
  "title": "Buy groceries",
  "description": "Milk, eggs, bread"
}
```

**Field Validation:**
- `title` (required): Non-empty string, max 200 characters
- `description` (optional): String, max 500 characters

**Response:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Buy groceries",
  "description": "Milk, eggs, bread",
  "completed": false,
  "created_at": "2025-01-15T10:30:45.123456Z"
}
```

**Error Responses:**
- `422 Unprocessable Entity` — Validation error (empty title, missing title, field too long, extra fields)
- `500 Internal Server Error` — Unexpected server error

---

### 2. List All Todos
**`GET /todos`** — Retrieve all todos.

**Status Code:** `200 OK`

**Request:** (no body)

**Response:**
```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "title": "Buy groceries",
    "description": "Milk, eggs, bread",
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
- Returns empty list `[]` if no todos exist
- Returns todos in insertion order
- No pagination (all todos returned)

---

### 3. Get Single Todo
**`GET /todos/{id}`** — Retrieve a specific todo by ID.

**Status Code:** `200 OK` (or `404 Not Found`)

**Path Parameter:**
- `id`: Todo UUID4 identifier

**Request:** (no body)

**Response:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Buy groceries",
  "description": "Milk, eggs, bread",
  "completed": false,
  "created_at": "2025-01-15T10:30:45.123456Z"
}
```

**Error Responses:**
- `404 Not Found` — Todo with given ID does not exist

---

### 4. Update Todo
**`PUT /todos/{id}`** — Update an existing todo.

**Status Code:** `200 OK` (or `404 Not Found`)

**Path Parameter:**
- `id`: Todo UUID4 identifier

**Request:**
```json
{
  "title": "Buy groceries and cook dinner",
  "description": "Updated description",
  "completed": true
}
```

**Field Validation:**
- `title` (optional): If provided, non-empty string, max 200 characters
- `description` (optional): String, max 500 characters
- `completed` (optional): Boolean
- **At least one field must be provided**
- Extra fields are rejected

**Behavior:**
- Only provided fields are updated
- Omitted fields remain unchanged
- `id` and `created_at` are never modified

**Response:**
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
- `404 Not Found` — Todo with given ID does not exist
- `422 Unprocessable Entity` — Validation error (empty title, no fields provided, field too long, extra fields)

---

### 5. Delete Todo
**`DELETE /todos/{id}`** — Delete a todo by ID.

**Status Code:** `204 No Content` (or `404 Not Found`)

**Path Parameter:**
- `id`: Todo UUID4 identifier

**Request:** (no body)

**Response:** (empty body)

**Error Responses:**
- `404 Not Found` — Todo with given ID does not exist

---

## Data Model

### Todo Schema

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Buy groceries",
  "description": "Milk, eggs, bread",
  "completed": false,
  "created_at": "2025-01-15T10:30:45.123456Z"
}
```

### Field Documentation

| Field | Type | Required | Constraints | Notes |
|-------|------|----------|-------------|-------|
| `id` | string (UUID4) | ✅ Auto-generated | Immutable | Unique identifier, set on creation |
| `title` | string | ✅ | Min 1 char, Max 200 chars | Non-empty required on creation; optional on updates |
| `description` | string or null | ❌ | Max 500 chars | Optional, defaults to null |
| `completed` | boolean | ❌ | true or false | Optional, defaults to false on creation |
| `created_at` | string (ISO 8601) | ✅ Auto-generated | Immutable | UTC timestamp with microseconds, e.g., `2025-01-15T10:30:45.123456Z` |

### Validation Rules

**On Creation (POST /todos):**
- `title` is **required**
- `title` must be **non-empty** (length > 0)
- `title` max **200 characters**
- `description` is optional, max **500 characters**
- **Extra fields are rejected** (strict schema)

**On Update (PUT /todos/{id}):**
- All fields are **optional**
- `title` if provided: non-empty, max 200 chars
- `description` if provided: max 500 chars
- `completed` if provided: must be boolean
- **At least one field must be present**
- **Extra fields are rejected** (strict schema)

---

## Thread Safety & Concurrency

The API uses **in-memory dictionary storage** protected by a **threading.Lock** for thread-safe mutations.

### Design

```python
todos: dict[str, dict] = {}          # All todo data
todos_lock = threading.Lock()        # Protects mutations

# Read operation
with todos_lock:
    snapshot = list(todos.values())

# Write operation
with todos_lock:
    todos[id] = new_todo
    # mutation happens atomically
```

### Guarantees

- **Atomic mutations:** All reads/writes acquire lock exclusively
- **Race condition safe:** Multiple concurrent requests are serialized
- **No deadlocks:** Single lock, acquire-mutate-release pattern
- **No lost updates:** Lock protects entire mutation

### Limitations

- **Single-threaded bottleneck:** Lock serializes all concurrent writes
- **Not horizontally scalable:** In-memory dict is local to one process
- **Data lost on restart:** No persistence layer

### For Production

To scale beyond MVP, replace threading.Lock + in-memory dict with:
1. **SQLite** or **PostgreSQL** for persistence
2. **SQLAlchemy ORM** for transactions (replaces Lock)
3. **Redis** for distributed cache (if multi-instance)
4. **Async endpoints** with `async def` and proper connection pooling

---

## Example Requests

### Create a Todo (curl)

```bash
curl -X POST http://localhost:8000/todos \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Buy groceries",
    "description": "Milk, eggs, bread"
  }'
```

**Response:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Buy groceries",
  "description": "Milk, eggs, bread",
  "completed": false,
  "created_at": "2025-01-15T10:30:45.123456Z"
}
```

### List All Todos (curl)

```bash
curl http://localhost:8000/todos
```

### Get a Single Todo (curl)

```bash
curl http://localhost:8000/todos/550e8400-e29b-41d4-a716-446655440000
```

### Update a Todo (curl)

```bash
curl -X PUT http://localhost:8000/todos/550e8400-e29b-41d4-a716-446655440000 \
  -H "Content-Type: application/json" \
  -d '{
    "completed": true
  }'
```

### Delete a Todo (curl)

```bash
curl -X DELETE http://localhost:8000/todos/550e8400-e29b-41d4-a716-446655440000
```

---

## Testing

### Run All Tests

```bash
pytest test_main.py -v
```

### Run Specific Test Class

```bash
pytest test_main.py::TestCreateTodo -v
```

### Run Tests with Coverage

```bash
pytest test_main.py -v --cov=main --cov-report=term-missing
```

**Expected Coverage:** >95% of `main.py` code

### Test Structure

The test suite (`test_main.py`) covers:

1. **Happy Path:** All 5 endpoints work correctly
2. **Validation Errors:** Field length, empty strings, missing fields, extra fields
3. **404 Scenarios:** GET, PUT, DELETE nonexistent todos
4. **Partial Updates:** Updating individual fields without affecting others
5. **Edge Cases:** Empty list, special characters, UUID format, timestamp format
6. **HTTP Status Codes:** Verify 201, 200, 204, 404, 422 responses
7. **Integration:** Full CRUD workflows, multiple todos, data isolation
8. **Schema Consistency:** Response structure is uniform across endpoints

### Example Test Output

```
test_main.py::TestCreateTodo::test_create_todo_minimal PASSED
test_main.py::TestCreateTodo::test_create_todo_with_description PASSED
test_main.py::TestCreateTodo::test_create_todo_special_characters PASSED
...
================================ 60 passed in 2.34s ================================
```

---

## Architecture Overview

### Tech Stack

| Component | Technology | Reason |
|-----------|-----------|--------|
| **Web Framework** | FastAPI | Built-in validation, OpenAPI docs, async ready |
| **ASGI Server** | uvicorn | Standard FastAPI server, simple to run |
| **Validation** | Pydantic v2 | Type hints, automatic error messages, JSON serialization |
| **Testing** | pytest + TestClient | FastAPI-native, easy to use, comprehensive assertions |
| **Storage** | In-memory dict + threading.Lock | MVP requirement, thread-safe |
| **ID Generation** | UUID4 | Unique, no database required, production-ready |

### File Structure

```
/workspace/todo_app/
├── main.py              # FastAPI app, all 5 endpoints and models (~250 lines)
├── test_main.py         # Comprehensive pytest test suite (~500 lines)
├── ARCHITECTURE.md      # Full API specification and design decisions
├── README.md            # This file
└── requirements.txt     # Python dependencies
```

### Endpoints at a Glance

| Method | Endpoint | Status | Description |
|--------|----------|--------|-------------|
| `POST` | `/todos` | 201 | Create new todo |
| `GET` | `/todos` | 200 | List all todos |
| `GET` | `/todos/{id}` | 200 / 404 | Get single todo |
| `PUT` | `/todos/{id}` | 200 / 404 | Update todo |
| `DELETE` | `/todos/{id}` | 204 / 404 | Delete todo |

---

## Troubleshooting

### Port Already in Use

```bash
# If port 8000 is busy, use a different port
uvicorn main:app --reload --port 8001
```

### Import Errors

```bash
# Ensure you're in the project directory
cd /workspace/todo_app

# Activate the virtual environment
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

### Tests Fail with "ModuleNotFoundError: No module named 'main'"

```bash
# Ensure test file and main.py are in same directory
# Run pytest from /workspace/todo_app
cd /workspace/todo_app
pytest test_main.py -v
```

---

## Future Extensions (Out of Scope)

If you expand this project beyond MVP:
- **Database:** Add SQLite/PostgreSQL for persistence
- **Categories:** Support todo categories/tags
- **Deadlines:** Add due dates and priority
- **Users:** Multi-user support with authentication
- **Async:** Convert to `async def` endpoints
- **Pagination:** Limit/offset or cursor-based pagination
- **Search:** Full-text search by title/description
- **Soft Deletes:** Archive todos instead of permanent deletion

---

## License

MIT License — Feel free to use this API as a foundation for your project.
