# TickTick Open API — Endpoint Quick Reference

Base URL: `https://api.ticktick.com`
Auth: `Authorization: Bearer <access_token>`

## Authentication

| Step | URL | Method | Notes |
|------|-----|--------|-------|
| Authorize | `https://ticktick.com/oauth/authorize` | GET | Query: `client_id`, `scope`, `state`, `redirect_uri`, `response_type=code` |
| Token Exchange | `https://ticktick.com/oauth/token` | POST | Basic Auth (client_id:client_secret), Body: `grant_type=authorization_code`, `code`, `scope`, `redirect_uri` |
| Refresh Token | `https://ticktick.com/oauth/token` | POST | Basic Auth, Body: `grant_type=refresh_token`, `refresh_token`, `scope` |

**Scopes:** `tasks:write tasks:read`

## Task Endpoints

| Endpoint | Method | Path | Required Fields |
|----------|--------|------|-----------------|
| Get Task | GET | `/open/v1/project/{projectId}/task/{taskId}` | projectId, taskId |
| Create Task | POST | `/open/v1/task` | title, projectId |
| Update Task | POST | `/open/v1/task/{taskId}` | id, projectId |
| Complete Task | POST | `/open/v1/project/{projectId}/task/{taskId}/complete` | projectId, taskId |
| Delete Task | DELETE | `/open/v1/project/{projectId}/task/{taskId}` | projectId, taskId |
| Move Task | POST | `/open/v1/task/move` | fromProjectId, toProjectId, taskId (array) |
| Completed Tasks | POST | `/open/v1/task/completed` | projectIds, startDate, endDate |
| Filter Tasks | POST | `/open/v1/task/filter` | projectIds, startDate, endDate, priority, tag, status |

## Project Endpoints

| Endpoint | Method | Path | Required Fields |
|----------|--------|------|-----------------|
| Get All Projects | GET | `/open/v1/project` | — |
| Get Project | GET | `/open/v1/project/{projectId}` | projectId |
| Get Project Data | GET | `/open/v1/project/{projectId}/data` | projectId |
| Create Project | POST | `/open/v1/project` | name |
| Update Project | POST | `/open/v1/project/{projectId}` | id |
| Delete Project | DELETE | `/open/v1/project/{projectId}` | projectId |

## Focus Endpoints

| Endpoint | Method | Path | Query Params |
|----------|--------|------|-------------|
| Get Focus | GET | `/open/v1/focus/{focusId}` | `type` (0=Pomodoro, 1=Timing) |
| Get Focuses | GET | `/open/v1/focus` | `from`, `to`, `type` (max 30-day range) |
| Delete Focus | DELETE | `/open/v1/focus/{focusId}` | `type` |

## Habit Endpoints

| Endpoint | Method | Path | Notes |
|----------|--------|------|-------|
| Get Habit | GET | `/open/v1/habit/{habitId}` | — |
| Get All Habits | GET | `/open/v1/habit` | — |
| Create Habit | POST | `/open/v1/habit` | Required: `name` (max 1000 chars) |
| Update Habit | POST | `/open/v1/habit/{habitId}` | — |
| Check-In | POST | `/open/v1/habit/{habitId}/checkin` | `stamp` (YYYYMMDD int), `value` |
| Get Check-Ins | GET | `/open/v1/habit/checkins` | `habitIds` (comma-sep), `from`, `to` (YYYYMMDD ints) |

## Enum Values

- **Priority:** `0`=None, `1`=Low, `3`=Medium, `5`=High
- **Task Status:** `0`=Normal, `2`=Completed
- **Focus Type:** `0`=Pomodoro, `1`=Timing
- **Project Kind:** `TASK`, `NOTE`
- **Project ViewMode:** `list`, `kanban`, `timeline`
- **Task Kind:** `TEXT`, `NOTE`, `CHECKLIST`

## HTTP Status Codes

| Code | Meaning | Action |
|------|---------|--------|
| 200 | Success | Process response |
| 400 | Bad Request | Check body format |
| 401 | Unauthorized | Refresh token |
| 403 | Forbidden | Check scopes |
| 404 | Not Found | Verify IDs |
| 429 | Rate Limited | Check Retry-After header |
| 500 | Server Error | Retry with backoff |