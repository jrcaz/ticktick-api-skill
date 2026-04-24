---
name: ticktick
description: TickTick task management API — authenticate via OAuth 2.0, manage tasks, projects, habits, and focus sessions using the TickTick Open API.
version: 1.0.0
author: Rex Agent
license: MIT
metadata:
  hermes:
    tags: [Task-Management, TickTick, OAuth, Productivity, API]
    related_skills: [linear, notion, obsidian]
---

# TickTick API Skill

Manage tasks, projects, habits, and focus sessions via the [TickTick Open API](https://developer.ticktick.com/docs#/openapi). Provides a Python helper (`ticktick_api.py`) for authenticated API calls and task management workflows.

## Prerequisites

1. **TickTick account** — [sign up](https://ticktick.com/signup)
2. **Developer app** — Create one at [developer.ticktick.com/manage](https://developer.ticktick.com/manage)
3. **OAuth credentials** — `client_id` and `client_secret` from your app
4. **Python 3** with `requests` library (`pip install requests`)

## Setup — OAuth 2.0 Authentication

TickTick uses OAuth 2.0 Authorization Code flow. Complete authentication once, then refresh automatically.

### Step 1: Configure Credentials

Store credentials in the environment or a config file:

```bash
# Option A: Environment variables
export TICKTICK_CLIENT_ID="your_client_id"
export TICKTICK_CLIENT_SECRET="your_client_secret"
export TICKTICK_REDIRECT_URI="http://127.0.0.1:8080/callback"

# Option B: Config file at ~/.ticktick/config.json
mkdir -p ~/.ticktick
cat > ~/.ticktick/config.json << 'EOF'
{
  "client_id": "your_client_id",
  "client_secret": "your_client_secret",
  "redirect_uri": "http://127.0.0.1:8080/callback",
  "access_token": "",
  "refresh_token": "",
  "token_expires_at": 0
}
EOF
```

### Step 2: Authorize (One-Time)

Run the auth helper to get tokens:

```bash
python3 scripts/ticktick_auth.py authorize
```

This opens a browser for the user to log in and authorize. After consent, the callback captures the `code` and exchanges it for tokens. Tokens are saved to `~/.ticktick/config.json`.

### Step 3: Automatic Refresh

The API helper script (`scripts/ticktick_api.py`) auto-refreshes expired tokens. No manual intervention needed after initial auth.

**Use the helper for all API calls** — it handles auth headers, token refresh, and error handling automatically.

---

## API Base URL

```
https://api.ticktick.com
```

All endpoints below are relative to this base. Use `Bearer` token auth:

```
Authorization: Bearer <access_token>
```

---

## Endpoints Reference

### Task API

#### Get Task
```
GET /open/v1/project/{projectId}/task/{taskId}
```
- **Path params:** `projectId`, `taskId`
- **Response:** `Task` object

#### Create Task
```
POST /open/v1/task
```
- **Body:** `Task` object (required: `title`, `projectId`)
- **Response:** Created `Task` object

**Example:**
```json
{
  "title": "Buy groceries",
  "projectId": "abc123",
  "content": "Milk, eggs, bread",
  "priority": 1,
  "startDate": "2024-01-15T09:00:00+0000",
  "dueDate": "2024-01-15T17:00:00+0000",
  "isAllDay": false,
  "timeZone": "America/New_York"
}
```

#### Update Task
```
POST /open/v1/task/{taskId}
```
- **Path params:** `taskId`
- **Body:** `Task` object with updated fields (required: `id`, `projectId`)
- **Response:** Updated `Task` object

#### Complete Task
```
POST /open/v1/project/{projectId}/task/{taskId}/complete
```
- **Path params:** `projectId`, `taskId`
- **Response:** Empty on success

#### Delete Task
```
DELETE /open/v1/project/{projectId}/task/{taskId}
```
- **Path params:** `projectId`, `taskId`
- **Response:** Empty on success

#### Move Task
```
POST /open/v1/task/move
```
- **Body:** Array of `MoveTaskItem` objects
```json
[
  {
    "fromProjectId": "project1",
    "toProjectId": "project2",
    "taskId": "task123"
  }
]
```

#### List Completed Tasks
```
POST /open/v1/task/completed
```
- **Body:**
```json
{
  "projectIds": ["abc123"],
  "startDate": "2024-01-01T00:00:00+0000",
  "endDate": "2024-01-31T23:59:59+0000"
}
```

#### Filter Tasks
```
POST /open/v1/task/filter
```
- **Body:**
```json
{
  "projectIds": ["abc123"],
  "startDate": "2024-01-01T00:00:00+0000",
  "endDate": "2024-01-31T23:59:59+0000",
  "priority": [1, 3, 5],
  "tag": "work",
  "status": 0
}
```
- **status:** `0` = Normal, `2` = Completed

---

### Project API

#### Get User Projects
```
GET /open/v1/project
```
- **Response:** Array of `Project` objects

#### Get Project By ID
```
GET /open/v1/project/{projectId}
```
- **Response:** `Project` object

#### Get Project With Data
```
GET /open/v1/project/{projectId}/data
```
- **Response:** `ProjectData` object (includes tasks and columns)

#### Create Project
```
POST /open/v1/project
```
- **Body:** `Project` object (required: `name`)
- **Response:** Created `Project` object

#### Update Project
```
POST /open/v1/project/{projectId}
```
- **Body:** `Project` object with updated fields
- **Response:** Updated `Project` object

#### Delete Project
```
DELETE /open/v1/project/{projectId}
```
- **Response:** Empty on success

---

### Focus API

#### Get Focus By ID
```
GET /open/v1/focus/{focusId}?type=
```
- **Query params:** `type` — `0` = Pomodoro, `1` = Timing

#### Get Focuses By Time Range
```
GET /open/v1/focus?from=&to=&type=
```
- **Query params:** `from`, `to` (timestamps), `type` (0 or 1)
- **Note:** Max 30-day range

#### Delete Focus
```
DELETE /open/v1/focus/{focusId}?type=
```

---

### Habit API

#### Get Habit By ID
```
GET /open/v1/habit/{habitId}
```

#### Get All Habits
```
GET /open/v1/habit
```

#### Create Habit
```
POST /open/v1/habit
```
- **Body:** `OpenHabit` object (required: `name`, max 1000 chars)

#### Update Habit
```
POST /open/v1/habit/{habitId}
```
- **Body:** `OpenHabit` object with updated fields

#### Create/Update Habit Check-In
```
POST /open/v1/habit/{habitId}/checkin
```
- **Body:**
```json
{
  "stamp": 20240115,
  "value": 1
}
```
- **stamp format:** `YYYYMMDD` as integer

#### Get Habit Check-Ins
```
GET /open/v1/habit/checkins?habitIds=&from=&to=
```
- **Query params:** `habitIds` (comma-separated), `from`, `to` (YYYYMMDD as integers)

---

## Data Models

### Task
| Field | Type | Description |
|-------|------|-------------|
| id | string | Task ID |
| projectId | string | **Required.** Parent project |
| title | string | **Required.** Task title |
| isAllDay | boolean | All-day flag |
| completedTime | string | ISO timestamp when completed |
| content | string | Task body/content |
| desc | string | Task description |
| dueDate | string | ISO timestamp due date |
| items | ChecklistItem[] | Checklist items |
| priority | int | `0`=None, `1`=Low, `3`=Medium, `5`=High |
| reminders | string[] | Reminder strings |
| repeatFlag | string | Repeat rule (iCal RRULE format) |
| sortOrder | long | Sort position (4611686018427387903 default) |
| startDate | string | ISO timestamp start date |
| status | int | `0`=Normal, `2`=Completed |
| timeZone | string | IANA timezone (e.g., "America/New_York") |
| kind | string | `TEXT`, `NOTE`, or `CHECKLIST` |

### Project
| Field | Type | Description |
|-------|------|-------------|
| id | string | Project ID |
| name | string | **Required.** Project name |
| color | string | Color hex code |
| sortOrder | long | Sort position |
| closed | boolean | Whether the project is archived |
| groupId | string | Group/folder ID |
| viewMode | string | `list`, `kanban`, or `timeline` |
| permission | string | `read`, `write`, or `comment` |
| kind | string | `TASK` or `NOTE` |

### Column
| Field | Type | Description |
|-------|------|-------------|
| id | string | Column ID |
| projectId | string | Parent project |
| name | string | Column name |
| sortOrder | long | Sort position |

### ProjectData
| Field | Type | Description |
|-------|------|-------------|
| project | Project | Project metadata |
| tasks | Task[] | All tasks in project |
| columns | Column[] | Kanban columns |

### ChecklistItem
| Field | Type | Description |
|-------|------|-------------|
| id | string | Item ID |
| title | string | Item text |
| status | int | `0`=Normal, `1`=Completed |
| completedTime | string | ISO timestamp |
| isAllDay | boolean | All-day flag |
| sortOrder | long | Sort position |
| startDate | string | ISO timestamp |
| timeZone | string | IANA timezone |

### OpenFocus
| Field | Type | Description |
|-------|------|-------------|
| id | string | Focus ID |
| userId | string | User ID |
| type | int | `0`=Pomodoro, `1`=Timing |
| taskId | string | Linked task |
| note | string | Focus note |
| tasks | OpenPomodoroTaskBrief[] | Linked pomodoro tasks |
| status | int | Focus status |
| startTime | string | ISO timestamp |
| endTime | string | ISO timestamp |
| pauseDuration | int | Pause duration in seconds |
| duration | int | Total duration in seconds |
| etag | string | ETag for concurrency |

### OpenPomodoroTaskBrief
| Field | Type | Description |
|-------|------|-------------|
| taskId | string | Task ID |
| title | string | Task title |
| habitId | string | Linked habit |
| timerId | string | Timer ID |
| timerName | string | Timer name |
| startTime | string | ISO timestamp |
| endTime | string | ISO timestamp |

### OpenHabit
| Field | Type | Description |
|-------|------|-------------|
| id | string | Habit ID |
| name | string | **Required.** Habit name (max 1000 chars) |
| iconRes | string | Icon resource |
| color | string | Color hex |
| sortOrder | long | Sort position |
| status | int | Habit status |
| encouragement | string | Encouragement text |
| totalCheckIns | int | Total check-in count |
| type | string | Habit type |
| goal | int | Goal value |
| step | int | Step increment |
| unit | string | Unit label |
| repeatRule | string | iCal RRULE format |
| reminders | string[] | Reminder strings |
| recordEnable | boolean | Whether recording is enabled |
| targetDays | int | Target days per cycle |
| completedCycles | int | Completed habit cycles |
| etag | string | ETag for concurrency |

### OpenHabitCheckin
| Field | Type | Description |
|-------|------|-------------|
| id | string | Check-in ID |
| habitId | string | Parent habit |
| createdTime | string | ISO timestamp |
| modifiedTime | string | ISO timestamp |
| year | int | Check-in year |
| checkins | OpenHabitCheckinData[] | Daily check-in data |
| etag | string | ETag for concurrency |

### OpenHabitCheckinData
| Field | Type | Description |
|-------|------|-------------|
| id | string | Check-in data ID |
| stamp | int | Date as YYYYMMDD integer |
| time | string | ISO timestamp |
| opTime | string | Operation timestamp |
| value | int | Check-in value |
| goal | int | Goal value |
| status | int | Check-in status |

---

## Common Workflows

### Quick Task Creation
```python
from scripts.ticktick_api import TickTickAPI

api = TickTickAPI()
# Create a simple task (finds project ID automatically if name given)
task = api.create_task(title="Review PR #42", project_name="Work", priority=3, due_date="tomorrow")
```

### List Today's Tasks
```python
api = TickTickAPI()
projects = api.get_project_data(project_name="Work")
for task in projects["tasks"]:
    if task.get("startDate", "").startswith(today_str):
        print(f"  - {task['title']} (priority={task['priority']})")
```

### Complete a Task
```python
api = TickTickAPI()
task = api.find_task(title="Buy groceries")
api.complete_task(project_id=task["projectId"], task_id=task["id"])
```

### Habit Check-In
```python
api = TickTickAPI()
habits = api.get_all_habits()
api.checkin_habit(habit_id=habits[0]["id"], stamp=20240115, value=1)
```

### Filter Tasks by Tag and Priority
```python
api = TickTickAPI()
results = api.filter_tasks(
    priority=[3, 5],  # Medium and High only
    tag="urgent",
    status=0  # Open tasks only
)
```

---

## Error Handling

| HTTP Code | Meaning | Action |
|-----------|---------|--------|
| 200 | Success | Process response |
| 400 | Bad Request | Check request body format |
| 401 | Unauthorized | Refresh token or re-authorize |
| 403 | Forbidden | Check OAuth scope permissions |
| 404 | Not Found | Verify project/task ID |
| 429 | Rate Limited | Retry after `Retry-After` header |
| 500 | Server Error | Retry with backoff |

The helper script auto-refreshes tokens on 401 and raises descriptive exceptions for other errors.

---

## Rate Limits

TickTick does not publish official rate limits, but best practice is:
- **Max 1 request/second** sustained
- **Max 10 requests/second** burst
- **429 responses** include `Retry-After` header — respect it

---

## Pitfalls

1. **projectId is required for task creation** — Always provide a `projectId`. If you only know the project name, use `get_projects()` to look it up first.
2. **Priority values are NOT sequential** — They are `0` (None), `1` (Low), `3` (Medium), `5` (High). Using `2` or `4` will cause errors.
3. **Task status values** — `0` = Normal (open), `2` = Completed. There is no status `1`.
4. **Habit check-in stamps are integers** — The `stamp` field uses `YYYYMMDD` as an integer (e.g., `20240115`), not a string.
5. **Focus time range maximum** — Focus queries are limited to 30 days maximum per request.
6. **Move task uses POST with array body** — Even for a single task, wrap in an array.
7. **Filter/Completed endpoints use POST** — Unlike typical REST patterns, these use POST with a JSON body for filtering.
8. **OAuth redirect URI must match exactly** — Including trailing slashes and ports.
9. **Token refresh** — Access tokens expire. The helper handles this, but be aware if making raw calls.

---

## Files

- `scripts/ticktick_api.py` — Main API client (auth, CRUD, filtering)
- `scripts/ticktick_auth.py` — OAuth 2.0 authorization flow helper
- `references/api_endpoints.md` — Quick-reference endpoint table
- `templates/task_create.json` — Task creation template
- `templates/project_create.json` — Project creation template