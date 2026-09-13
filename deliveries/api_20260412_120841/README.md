# Task Management API

A FastAPI REST API for managing projects and tasks with user authentication, assignments, due dates, and priority levels.

## Setup

bash
git clone <repo-url> && cd task-api
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # set DATABASE_URL, SECRET_KEY
alembic upgrade head


## Run Locally

bash
uvicorn app.main:app --reload --port 8000


Visit `http://localhost:8000/docs` for interactive Swagger UI.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | Register a new user |
| POST | `/auth/login` | Obtain JWT token |
| GET | `/projects` | List user projects |
| POST | `/projects` | Create project |
| GET/PUT/DELETE | `/projects/{id}` | Retrieve / update / delete project |
| GET | `/projects/{id}/tasks` | List tasks in project |
| POST | `/tasks` | Create task (title, due_date, priority, assignee_id) |
| GET/PUT/DELETE | `/tasks/{id}` | Retrieve / update / delete task |
| PATCH | `/tasks/{id}/assign` | Assign task to user |

## Docker

bash
docker build -t task-api .
docker run -p 8000:8000 --env-file .env task-api
# or: docker compose up


## Example Requests

bash
# Register
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"a@b.com","password":"secret"}'

# Create task
curl -X POST http://localhost:8000/tasks \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"Ship v1","project_id":1,"priority":"high","due_date":"2026-05-01"}'