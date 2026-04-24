#!/usr/bin/env python3
"""TickTick Open API Client — authenticated wrapper for all endpoints.

Usage:
    from ticktick_api import TickTickAPI
    api = TickTickAPI()
    task = api.create_task(title="Buy milk", project_name="Personal")
    api.complete_task(task["projectId"], task["id"])

Requires initial OAuth setup via ticktick_auth.py.
Auto-refreshes expired tokens on 401 responses.
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    print("ERROR: 'requests' library required. Install with: pip install requests")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

CONFIG_DIR = Path(os.environ.get("TICKTICK_CONFIG_DIR", Path.home() / ".ticktick"))
CONFIG_FILE = CONFIG_DIR / "config.json"
BASE_URL = "https://api.ticktick.com"
TOKEN_URL = "https://ticktick.com/oauth/token"

# Priority constants
PRIORITY_NONE = 0
PRIORITY_LOW = 1
PRIORITY_MEDIUM = 3
PRIORITY_HIGH = 5

# Status constants
STATUS_NORMAL = 0
STATUS_COMPLETED = 2

# Focus type constants
FOCUS_POMODORO = 0
FOCUS_TIMING = 1

# Task kind constants
KIND_TEXT = "TEXT"
KIND_NOTE = "NOTE"
KIND_CHECKLIST = "CHECKLIST"


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def _load_config() -> dict:
    """Load config from file, creating defaults if missing."""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            return json.load(f)
    # Check environment variables
    client_id = os.environ.get("TICKTICK_CLIENT_ID", "")
    client_secret = os.environ.get("TICKTICK_CLIENT_SECRET", "")
    redirect_uri = os.environ.get("TICKTICK_REDIRECT_URI", "http://127.0.0.1:8080/callback")
    if not client_id or not client_secret:
        raise RuntimeError(
            "TickTick not configured. Run: python3 ticktick_auth.py authorize\n"
            "Or set TICKTICK_CLIENT_ID and TICKTICK_CLIENT_SECRET env vars."
        )
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "access_token": "",
        "refresh_token": "",
        "token_expires_at": 0,
    }


def _save_config(config: dict) -> None:
    """Persist config to disk."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)
    # Restrict permissions — contains secrets
    try:
        CONFIG_FILE.chmod(0o600)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# API Client
# ---------------------------------------------------------------------------

class TickTickAPI:
    """High-level TickTick API client with auto-refresh and convenience methods."""

    def __init__(self, config_path: str | None = None):
        global CONFIG_FILE
        if config_path:
            CONFIG_FILE = Path(config_path)
        self._config = _load_config()
        self._session = requests.Session()
        self._project_cache: list[dict] | None = None

    # -- Auth ---------------------------------------------------------------

    @property
    def _access_token(self) -> str:
        token = self._config.get("access_token", "")
        if not token:
            raise RuntimeError("No access token. Run: python3 ticktick_auth.py authorize")
        return token

    def _refresh_if_needed(self) -> None:
        """Refresh access token if expired (with 60-second buffer)."""
        expires_at = self._config.get("token_expires_at", 0)
        if time.time() >= expires_at - 60:
            refresh_token = self._config.get("refresh_token", "")
            if not refresh_token:
                raise RuntimeError("Token expired and no refresh token. Re-authorize: python3 ticktick_auth.py authorize")
            self._do_refresh(refresh_token)

    def _do_refresh(self, refresh_token: str) -> None:
        """Exchange refresh token for new access token."""
        import base64
        creds = base64.b64encode(
            f"{self._config['client_id']}:{self._config['client_secret']}".encode()
        ).decode()
        resp = requests.post(
            TOKEN_URL,
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/x-www-form-urlencoded"},
            data={"grant_type": "refresh_token", "refresh_token": refresh_token, "scope": "tasks:write tasks:read"},
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Token refresh failed ({resp.status_code}): {resp.text}")
        data = resp.json()
        self._config["access_token"] = data["access_token"]
        self._config["refresh_token"] = data.get("refresh_token", refresh_token)
        self._config["token_expires_at"] = time.time() + data.get("expires_in", 86400)
        _save_config(self._config)

    def _headers(self) -> dict:
        self._refresh_if_needed()
        return {"Authorization": f"Bearer {self._access_token}", "Content-Type": "application/json"}

    # -- Low-level request --------------------------------------------------

    def _request(self, method: str, path: str, *, retry_on_401: bool = True, **kwargs) -> Any:
        """Make an authenticated API request with auto-retry on 401."""
        url = f"{BASE_URL}{path}"
        kwargs.setdefault("headers", self._headers())
        # Allow JSON body passthrough
        if "json" in kwargs:
            kwargs["headers"]["Content-Type"] = "application/json"

        resp = self._session.request(method, url, **kwargs)

        if resp.status_code == 401 and retry_on_401:
            # Force refresh and retry once
            self._do_refresh(self._config["refresh_token"])
            kwargs["headers"] = self._headers()
            resp = self._session.request(method, url, **kwargs)

        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "1")
            raise RateLimitError(f"Rate limited. Retry after {retry_after}s.")

        if resp.status_code >= 400:
            raise APIError(f"TickTick API error {resp.status_code}: {resp.text}", status_code=resp.status_code)

        if resp.status_code == 204 or not resp.text:
            return None
        return resp.json()

    def _get(self, path: str, **kwargs) -> Any:
        return self._request("GET", path, **kwargs)

    def _post(self, path: str, body: dict | None = None, **kwargs) -> Any:
        if body is not None:
            kwargs["json"] = body
        return self._request("POST", path, **kwargs)

    def _delete(self, path: str, **kwargs) -> Any:
        return self._request("DELETE", path, **kwargs)

    # -- Project methods -----------------------------------------------------

    def get_projects(self, *, use_cache: bool = True) -> list[dict]:
        """Get all user projects. Caches result by default."""
        if use_cache and self._project_cache is not None:
            return self._project_cache
        projects = self._get("/open/v1/project")
        self._project_cache = projects
        return projects

    def get_project(self, project_id: str) -> dict:
        """Get a single project by ID."""
        return self._get(f"/open/v1/project/{project_id}")

    def get_project_data(self, project_id: str | None = None, project_name: str | None = None) -> dict:
        """Get project with its tasks and columns.
        Accepts either project_id or project_name (looked up automatically).
        """
        pid = project_id or self._resolve_project_id(project_name)
        return self._get(f"/open/v1/project/{pid}/data")

    def create_project(self, name: str, **kwargs) -> dict:
        """Create a new project. Required: name."""
        body = {"name": name, **kwargs}
        result = self._post("/open/v1/project", body)
        # Invalidate cache
        self._project_cache = None
        return result

    def update_project(self, project_id: str, **kwargs) -> dict:
        """Update a project."""
        body = {"id": project_id, **kwargs}
        return self._post(f"/open/v1/project/{project_id}", body)

    def delete_project(self, project_id: str) -> None:
        """Delete a project."""
        self._delete(f"/open/v1/project/{project_id}")
        self._project_cache = None

    def _resolve_project_id(self, name_or_id: str) -> str:
        """Resolve a project name to its ID, or pass through if already an ID."""
        # Try exact ID match first
        for p in self.get_projects():
            if p["id"] == name_or_id:
                return p["id"]
        # Try name match (case-insensitive)
        name_lower = name_or_id.lower()
        for p in self.get_projects():
            if p["name"].lower() == name_lower:
                return p["id"]
        # Partial match
        for p in self.get_projects():
            if name_lower in p["name"].lower():
                return p["id"]
        raise ValueError(f"Project not found: {name_or_id}")

    # -- Task methods -------------------------------------------------------

    def get_task(self, project_id: str, task_id: str) -> dict:
        """Get a single task by project and task ID."""
        return self._get(f"/open/v1/project/{project_id}/task/{task_id}")

    def create_task(
        self,
        title: str,
        project_id: str | None = None,
        project_name: str | None = None,
        content: str | None = None,
        desc: str | None = None,
        priority: int | None = None,
        due_date: str | None = None,
        start_date: str | None = None,
        is_all_day: bool | None = None,
        timezone: str | None = None,
        items: list[dict] | None = None,
        **kwargs,
    ) -> dict:
        """Create a task. Required: title + (project_id or project_name).

        Args:
            title: Task title (required)
            project_id: Project ID
            project_name: Project name (resolved to ID automatically)
            content: Task body text
            desc: Task description
            priority: 0=None, 1=Low, 3=Medium, 5=High
            due_date: Due date — ISO string, or 'today', 'tomorrow', '+3d'
            start_date: Start date — same formats as due_date
            is_all_day: All-day task flag
            timezone: IANA timezone string
            items: Checklist items list

        Returns:
            Created Task object
        """
        pid = project_id or self._resolve_project_id(project_name)
        body: dict = {"title": title, "projectId": pid}

        if content is not None:
            body["content"] = content
        if desc is not None:
            body["desc"] = desc
        if priority is not None:
            body["priority"] = priority
        if due_date is not None:
            body["dueDate"] = self._parse_date(due_date)
        if start_date is not None:
            body["startDate"] = self._parse_date(start_date)
        if is_all_day is not None:
            body["isAllDay"] = is_all_day
        if timezone is not None:
            body["timeZone"] = timezone
        if items is not None:
            body["items"] = items
        body.update(kwargs)

        return self._post("/open/v1/task", body)

    def update_task(self, task_id: str, project_id: str, **kwargs) -> dict:
        """Update a task. Required: task_id, project_id. Pass any Task fields to update."""
        body = {"id": task_id, "projectId": project_id, **kwargs}
        return self._post(f"/open/v1/task/{task_id}", body)

    def complete_task(self, project_id: str, task_id: str) -> None:
        """Mark a task as completed."""
        self._post(f"/open/v1/project/{project_id}/task/{task_id}/complete")

    def delete_task(self, project_id: str, task_id: str) -> None:
        """Delete a task."""
        self._delete(f"/open/v1/project/{project_id}/task/{task_id}")

    def move_task(self, from_project_id: str, to_project_id: str, task_id: str) -> None:
        """Move a task between projects."""
        self._post("/open/v1/task/move", [
            {"fromProjectId": from_project_id, "toProjectId": to_project_id, "taskId": task_id}
        ])

    def list_completed_tasks(
        self,
        project_ids: list[str] | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict]:
        """List completed tasks, optionally filtered."""
        body = {}
        if project_ids:
            body["projectIds"] = project_ids
        if start_date:
            body["startDate"] = self._parse_date(start_date)
        if end_date:
            body["endDate"] = self._parse_date(end_date)
        return self._post("/open/v1/task/completed", body)

    def filter_tasks(
        self,
        project_ids: list[str] | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        priority: list[int] | None = None,
        tag: str | None = None,
        status: int | None = None,
    ) -> list[dict]:
        """Filter tasks by criteria. status: 0=Normal, 2=Completed."""
        body = {}
        if project_ids:
            body["projectIds"] = project_ids
        if start_date:
            body["startDate"] = self._parse_date(start_date)
        if end_date:
            body["endDate"] = self._parse_date(end_date)
        if priority:
            body["priority"] = priority
        if tag:
            body["tag"] = tag
        if status is not None:
            body["status"] = status
        return self._post("/open/v1/task/filter", body)

    def find_task(self, title: str, project_id: str | None = None, project_name: str | None = None) -> dict | None:
        """Find a task by title (case-insensitive partial match).
        Search all projects or a specific one.
        """
        if project_id:
            projects_data = [self.get_project_data(project_id=project_id)]
        elif project_name:
            projects_data = [self.get_project_data(project_name=project_name)]
        else:
            all_projects = self.get_projects()
            projects_data = [self.get_project_data(project_id=p["id"]) for p in all_projects]

        title_lower = title.lower()
        for pdata in projects_data:
            for task in pdata.get("tasks", []):
                if title_lower in task.get("title", "").lower():
                    return task
        return None

    def list_tasks(self, project_id: str | None = None, project_name: str | None = None, status: int = STATUS_NORMAL) -> list[dict]:
        """List tasks, optionally filtered by project and status."""
        if project_id or project_name:
            pdata = self.get_project_data(project_id=project_id, project_name=project_name)
            return [t for t in pdata.get("tasks", []) if t.get("status", STATUS_NORMAL) == status]
        # All projects
        all_tasks = []
        for p in self.get_projects():
            pdata = self.get_project_data(project_id=p["id"])
            all_tasks.extend(t for t in pdata.get("tasks", []) if t.get("status", STATUS_NORMAL) == status)
        return all_tasks

    # -- Focus methods -------------------------------------------------------

    def get_focus(self, focus_id: str, focus_type: int = FOCUS_POMODORO) -> dict:
        """Get a focus session by ID. type: 0=Pomodoro, 1=Timing."""
        return self._get(f"/open/v1/focus/{focus_id}", params={"type": focus_type})

    def get_focuses_by_range(self, start_date: str, end_date: str, focus_type: int | None = None) -> list[dict]:
        """Get focuses in a time range (max 30 days)."""
        params = {"from": self._parse_date(start_date), "to": self._parse_date(end_date)}
        if focus_type is not None:
            params["type"] = focus_type
        return self._get("/open/v1/focus", params=params)

    def delete_focus(self, focus_id: str, focus_type: int = FOCUS_POMODORO) -> None:
        """Delete a focus session."""
        self._delete(f"/open/v1/focus/{focus_id}", params={"type": focus_type})

    # -- Habit methods -------------------------------------------------------

    def get_all_habits(self) -> list[dict]:
        """Get all habits."""
        return self._get("/open/v1/habit")

    def get_habit(self, habit_id: str) -> dict:
        """Get a single habit."""
        return self._get(f"/open/v1/habit/{habit_id}")

    def create_habit(self, name: str, **kwargs) -> dict:
        """Create a habit. Required: name (max 1000 chars)."""
        body = {"name": name, **kwargs}
        return self._post("/open/v1/habit", body)

    def update_habit(self, habit_id: str, **kwargs) -> dict:
        """Update a habit."""
        body = {"id": habit_id, **kwargs}
        return self._post(f"/open/v1/habit/{habit_id}", body)

    def checkin_habit(self, habit_id: str, stamp: int, value: int = 1) -> dict:
        """Check in a habit. stamp: YYYYMMDD as integer (e.g., 20240115)."""
        return self._post(f"/open/v1/habit/{habit_id}/checkin", {"stamp": stamp, "value": value})

    def get_habit_checkins(self, habit_ids: list[str], from_stamp: int, to_stamp: int) -> list[dict]:
        """Get habit check-ins. Stamps are YYYYMMDD integers."""
        params = {
            "habitIds": ",".join(habit_ids),
            "from": from_stamp,
            "to": to_stamp,
        }
        return self._get("/open/v1/habit/checkins", params=params)

    # -- Date helpers --------------------------------------------------------

    @staticmethod
    def _parse_date(date_str: str) -> str:
        """Parse date shorthand into ISO 8601 string.

        Supports:
            'today', 'tomorrow', '+Nd' (N days from now)
            ISO strings passed through as-is
        """
        if date_str in ("today", "Today"):
            return datetime.now().strftime("%Y-%m-%dT00:00:00+0000")
        if date_str in ("tomorrow", "Tomorrow"):
            return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%dT00:00:00+0000")
        if date_str.startswith("+") and date_str.endswith("d"):
            days = int(date_str[1:-1])
            return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%dT00:00:00+0000")
        # Pass through ISO strings
        return date_str

    def invalidate_cache(self) -> None:
        """Clear the project cache. Call after creating/deleting projects."""
        self._project_cache = None


# ---------------------------------------------------------------------------
# CLI interface
# ---------------------------------------------------------------------------

def _cli():
    """Quick CLI for common operations: python3 ticktick_api.py <command> [args]"""
    if len(sys.argv) < 2:
        print("Usage: python3 ticktick_api.py <command> [args]")
        print("Commands: projects, tasks, create-task, complete-task, habits, filter")
        sys.exit(1)

    api = TickTickAPI()
    cmd = sys.argv[1]

    if cmd == "projects":
        for p in api.get_projects():
            print(f"  {p['id']}  {p['name']}  (kind={p.get('kind', '?')})")
    elif cmd == "tasks":
        project = sys.argv[2] if len(sys.argv) > 2 else None
        tasks = api.list_tasks(project_name=project) if project else api.list_tasks()
        for t in tasks:
            priority_label = {0: "None", 1: "Low", 3: "Med", 5: "High"}.get(t.get("priority", 0), "?")
            print(f"  [{t.get('status', '?')}] {t.get('title', '?')} (prio={priority_label}) id={t['id']}")
    elif cmd == "create-task":
        title = sys.argv[2]
        project = sys.argv[3] if len(sys.argv) > 3 else None
        task = api.create_task(title=title, project_name=project or "Inbox")
        print(f"Created: {task.get('title')} (id={task.get('id')})")
    elif cmd == "complete-task":
        project_id = sys.argv[2]
        task_id = sys.argv[3]
        api.complete_task(project_id, task_id)
        print("Task completed!")
    elif cmd == "habits":
        for h in api.get_all_habits():
            print(f"  {h['id']}  {h['name']}  (checkins={h.get('totalCheckIns', 0)})")
    elif cmd == "filter":
        results = api.filter_tasks(status=0)
        for t in results:
            print(f"  {t.get('title', '?')} (prio={t.get('priority', '?')})")
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class APIError(Exception):
    """TickTick API error with status code."""
    def __init__(self, message: str, status_code: int = 0):
        super().__init__(message)
        self.status_code = status_code


class RateLimitError(APIError):
    """TickTick API rate limit hit."""
    pass


if __name__ == "__main__":
    _cli()