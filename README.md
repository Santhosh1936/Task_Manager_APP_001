# Team Task Manager

A full-stack task management app built with Python, FastAPI, SQLAlchemy, and a lightweight HTML/CSS/JavaScript frontend. Users can sign up, create projects, add teammates, assign tasks, and track progress with admin/member access control.

## Features

- Authentication with signup/login and JWT-based sessions
- Project creation and team membership management
- Role-based access control per project
- Task creation, assignment, status updates, and deletion
- Dashboard with project count, task stats, and overdue tracking
- SQL database support with SQLite locally and PostgreSQL on Railway

## Tech Stack

- Backend: FastAPI
- Database ORM: SQLAlchemy
- Database: SQLite locally, PostgreSQL on Railway
- Frontend: HTML, CSS, Vanilla JavaScript
- Deployment target: Railway

## Project Structure

```text
.
|-- app/
|   |-- config.py
|   |-- database.py
|   |-- main.py
|   |-- models.py
|   |-- schemas.py
|   `-- security.py
|-- scripts/
|   `-- seed_test_data.py
|-- static/
|   |-- app.js
|   |-- index.html
|   `-- styles.css
|-- .dockerignore
|-- .env.example
|-- Dockerfile
|-- Procfile
|-- railway.json
`-- requirements.txt
```

## Local Setup

1. Create a virtual environment:

```bash
python -m venv .venv
```

2. Activate it:

```bash
.venv\Scripts\activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Copy environment variables:

```bash
copy .env.example .env
```

The app auto-loads `.env` on startup, so the values there are used by local runs and by container runs where the platform does not inject them directly.

5. Run the app:

```bash
python -m uvicorn app.main:app --reload
```

6. Open:

```text
http://127.0.0.1:8000
```

## Seed Demo Data

To add ready-made testing data:

```bash
python scripts/seed_test_data.py
```

Demo logins:

- `admin@taskflow.dev` / `password123`
- `asha@taskflow.dev` / `password123`
- `rahul@taskflow.dev` / `password123`

You can also auto-seed demo data during startup by setting:

```text
SEED_DEMO_DATA_ON_STARTUP=true
```

## Default Workflow

1. Sign up two or more users.
2. Create a project with the first user. They become the project admin.
3. Add the second user to the project using their email.
4. Create tasks and assign them to teammates.
5. Log in as a member to update only the status of tasks assigned to them.

## Access Control

- Project admins can create projects, add members, create tasks, update any task, and delete tasks.
- Project members can view project data and update the status of tasks assigned to them.

## API Overview

- `POST /api/auth/signup`
- `POST /api/auth/login`
- `GET /api/me`
- `GET /api/dashboard`
- `GET /api/projects`
- `POST /api/projects`
- `GET /api/projects/{project_id}`
- `POST /api/projects/{project_id}/members`
- `GET /api/projects/{project_id}/members`
- `POST /api/projects/{project_id}/tasks`
- `PATCH /api/tasks/{task_id}`
- `DELETE /api/tasks/{task_id}`
- `GET /health`

## Railway Deployment

1. Push the repository to GitHub.
2. Create a new Railway project from the GitHub repo.
3. Add a PostgreSQL service in Railway.
4. Set these app environment variables:

```text
APP_ENV=production
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=<Railway Postgres connection string>
ACCESS_TOKEN_EXPIRE_MINUTES=1440
CORS_ALLOW_ORIGINS=https://your-app-domain.up.railway.app
AUTO_CREATE_TABLES=true
SEED_DEMO_DATA_ON_STARTUP=false
```

Railway provides the runtime `PORT` automatically, so do not set it manually in the service variables.

5. Optional: set `SEED_DEMO_DATA_ON_STARTUP=true` if you want live demo data after deploy.
6. Railway can run the app using the included `railway.json`, `Procfile`, or `Dockerfile`.
7. The included `railway.json` explicitly points Railway health checks at `GET /health`, which verifies both the API and the database connection before traffic switches to a new deployment.
8. Deploy and open the generated Railway URL.

## Production Notes

- The app refuses to start in production if `SECRET_KEY` is left on the default placeholder.
- If `CORS_ALLOW_ORIGINS` is not set in production, the static UI served from the same FastAPI app will still work, but cross-origin browser clients will be blocked until you add their exact origins.
- `GET /health` checks both the API and database connection, which is useful for Railway health checks.
- `CORS_ALLOW_ORIGINS` should be set to your live Railway URL in production.
- SQLite is fine locally, but Railway PostgreSQL is recommended for deployment.

## Submission Checklist

- Live URL: add your Railway deployment link
- GitHub Repo: add your repository link
- README: this file
- Demo Video: record a 2 to 5 minute walkthrough showing signup, project creation, member addition, task assignment, and dashboard updates
