from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from .config import DEFAULT_SECRET_KEY, settings
from .database import Base, engine, get_db
from .models import Project, ProjectMembership, Task, User
from .schemas import (
    AuthResponse,
    DashboardOut,
    DashboardTaskOut,
    MemberAdd,
    ProjectCreate,
    ProjectDetailOut,
    ProjectMemberOut,
    ProjectOut,
    ProjectSummaryOut,
    TaskCreate,
    TaskOut,
    TaskUpdate,
    UserCreate,
    UserLogin,
    UserOut,
)
from .security import create_access_token, decode_access_token, hash_password, verify_password


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Team Task Manager", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

auth_scheme = HTTPBearer(auto_error=False)


@app.on_event("startup")
def on_startup():
    if settings.is_production and settings.secret_key == DEFAULT_SECRET_KEY:
        raise RuntimeError("SECRET_KEY must be set in production before starting the app.")

    if settings.auto_create_tables:
        Base.metadata.create_all(bind=engine)

    if settings.seed_demo_data_on_startup:
        from scripts.seed_test_data import seed

        seed()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(auth_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    user_id = decode_access_token(credentials.credentials)
    if not user_id or not user_id.isdigit():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    user = db.get(User, int(user_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def get_membership_or_404(db: Session, project_id: int, user_id: int) -> ProjectMembership:
    membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this project")
    return membership


def get_project_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def require_admin_membership(db: Session, project_id: int, user_id: int) -> ProjectMembership:
    membership = get_membership_or_404(db, project_id, user_id)
    if membership.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return membership


def serialize_task(task: Task) -> TaskOut:
    return TaskOut(
        id=task.id,
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        due_date=task.due_date,
        project_id=task.project_id,
        assignee_id=task.assignee_id,
        assignee_name=task.assignee.name if task.assignee else None,
        creator_name=task.creator.name if task.creator else None,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def build_project_summary(tasks: list[Task]) -> ProjectSummaryOut:
    today = date.today()
    total = len(tasks)
    completed = sum(1 for task in tasks if task.status == "done")
    overdue = sum(1 for task in tasks if task.due_date and task.due_date < today and task.status != "done")
    return ProjectSummaryOut(total_tasks=total, completed_tasks=completed, overdue_tasks=overdue)


def serialize_project(project: Project, current_role: str) -> ProjectOut:
    summary = build_project_summary(project.tasks)
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        due_date=project.due_date,
        created_at=project.created_at,
        current_role=current_role,
        summary=summary,
    )


@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "environment": settings.app_env}


@app.post("/api/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(str(user.id))
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(str(user.id))
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@app.get("/api/me", response_model=UserOut)
def read_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@app.get("/api/users")
def search_users(
    search: str = Query(default="", min_length=0, max_length=255),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(User).order_by(User.name.asc()).limit(10)
    if search.strip():
        term = f"%{search.strip().lower()}%"
        query = (
            select(User)
            .where(func.lower(User.name).like(term) | func.lower(User.email).like(term))
            .order_by(User.name.asc())
            .limit(10)
        )

    users = db.scalars(query).all()
    return [
        {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "is_current_user": user.id == current_user.id,
        }
        for user in users
    ]


@app.get("/api/projects", response_model=list[ProjectOut])
def list_projects(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memberships = db.scalars(
        select(ProjectMembership)
        .where(ProjectMembership.user_id == current_user.id)
        .options(joinedload(ProjectMembership.project).joinedload(Project.tasks))
        .order_by(ProjectMembership.joined_at.desc())
    ).all()

    return [serialize_project(item.project, item.role) for item in memberships]


@app.post("/api/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = Project(
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        due_date=payload.due_date,
        created_by_id=current_user.id,
    )
    db.add(project)
    db.flush()
    db.add(ProjectMembership(project_id=project.id, user_id=current_user.id, role="admin"))
    db.commit()
    db.refresh(project)
    return serialize_project(project, "admin")


@app.get("/api/projects/{project_id}", response_model=ProjectDetailOut)
def get_project_detail(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = get_membership_or_404(db, project_id, current_user.id)
    project = db.scalar(
        select(Project)
        .where(Project.id == project_id)
        .options(
            joinedload(Project.memberships).joinedload(ProjectMembership.user),
            joinedload(Project.tasks).joinedload(Task.assignee),
            joinedload(Project.tasks).joinedload(Task.creator),
        )
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    tasks = sorted(project.tasks, key=lambda item: (item.status, item.due_date or date.max, -item.id))
    members = sorted(project.memberships, key=lambda item: (item.role != "admin", item.user.name.lower()))

    return ProjectDetailOut(
        id=project.id,
        name=project.name,
        description=project.description,
        due_date=project.due_date,
        created_at=project.created_at,
        current_role=membership.role,
        members=[
            ProjectMemberOut(
                membership_id=item.id,
                user_id=item.user_id,
                name=item.user.name,
                email=item.user.email,
                role=item.role,
                joined_at=item.joined_at,
            )
            for item in members
        ],
        tasks=[serialize_task(task) for task in tasks],
        summary=build_project_summary(project.tasks),
    )


@app.post("/api/projects/{project_id}/members", response_model=ProjectMemberOut, status_code=status.HTTP_201_CREATED)
def add_project_member(
    project_id: int,
    payload: MemberAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_admin_membership(db, project_id, current_user.id)
    get_project_or_404(db, project_id)

    user = db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found. Ask them to sign up before adding them to the project.",
        )

    existing_membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user.id,
        )
    )
    if existing_membership:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User is already in this project")

    membership = ProjectMembership(project_id=project_id, user_id=user.id, role=payload.role)
    db.add(membership)
    db.commit()
    db.refresh(membership)
    db.refresh(user)
    return ProjectMemberOut(
        membership_id=membership.id,
        user_id=user.id,
        name=user.name,
        email=user.email,
        role=membership.role,
        joined_at=membership.joined_at,
    )


@app.get("/api/projects/{project_id}/members", response_model=list[ProjectMemberOut])
def list_project_members(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_membership_or_404(db, project_id, current_user.id)
    memberships = db.scalars(
        select(ProjectMembership)
        .where(ProjectMembership.project_id == project_id)
        .options(joinedload(ProjectMembership.user))
        .order_by(ProjectMembership.role.desc(), ProjectMembership.joined_at.asc())
    ).all()
    return [
        ProjectMemberOut(
            membership_id=item.id,
            user_id=item.user_id,
            name=item.user.name,
            email=item.user.email,
            role=item.role,
            joined_at=item.joined_at,
        )
        for item in memberships
    ]


@app.post("/api/projects/{project_id}/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: int,
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_membership_or_404(db, project_id, current_user.id)
    get_project_or_404(db, project_id)

    if payload.assignee_id is not None:
        assignee_membership = db.scalar(
            select(ProjectMembership).where(
                ProjectMembership.project_id == project_id,
                ProjectMembership.user_id == payload.assignee_id,
            )
        )
        if assignee_membership is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Assignee must be part of the project")

    task = Task(
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        priority=payload.priority,
        due_date=payload.due_date,
        project_id=project_id,
        created_by_id=current_user.id,
        assignee_id=payload.assignee_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    task = db.scalar(
        select(Task)
        .where(Task.id == task.id)
        .options(joinedload(Task.assignee), joinedload(Task.creator))
    )
    return serialize_task(task)


@app.patch("/api/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .options(joinedload(Task.assignee), joinedload(Task.creator))
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    membership = get_membership_or_404(db, task.project_id, current_user.id)
    is_admin = membership.role == "admin"

    if not is_admin:
        allowed_only_status = payload.status is not None and all(
            getattr(payload, field_name) is None
            for field_name in ["title", "description", "priority", "due_date", "assignee_id"]
        )
        if task.assignee_id != current_user.id or not allowed_only_status:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Members can only update the status of their own assigned tasks",
            )

    if payload.assignee_id is not None:
        assignee_membership = db.scalar(
            select(ProjectMembership).where(
                ProjectMembership.project_id == task.project_id,
                ProjectMembership.user_id == payload.assignee_id,
            )
        )
        if assignee_membership is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Assignee must belong to the project")

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(task, key, value)

    db.commit()
    db.refresh(task)
    task = db.scalar(
        select(Task)
        .where(Task.id == task.id)
        .options(joinedload(Task.assignee), joinedload(Task.creator))
    )
    return serialize_task(task)


@app.delete("/api/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    require_admin_membership(db, task.project_id, current_user.id)
    db.delete(task)
    db.commit()


@app.get("/api/dashboard", response_model=DashboardOut)
def get_dashboard(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memberships = db.scalars(
        select(ProjectMembership).where(ProjectMembership.user_id == current_user.id)
    ).all()
    project_ids = [membership.project_id for membership in memberships]

    if not project_ids:
        return DashboardOut(
            total_projects=0,
            total_tasks=0,
            todo_tasks=0,
            in_progress_tasks=0,
            completed_tasks=0,
            overdue_tasks=0,
            my_tasks=[],
        )

    tasks = db.scalars(
        select(Task)
        .where(Task.project_id.in_(project_ids))
        .options(joinedload(Task.project))
        .order_by(Task.due_date.asc().nulls_last(), Task.created_at.desc())
    ).all()

    today = date.today()
    todo = sum(1 for task in tasks if task.status == "todo")
    in_progress = sum(1 for task in tasks if task.status == "in_progress")
    completed = sum(1 for task in tasks if task.status == "done")
    overdue = sum(1 for task in tasks if task.due_date and task.due_date < today and task.status != "done")
    my_tasks = [
        DashboardTaskOut(
            id=task.id,
            title=task.title,
            status=task.status,
            due_date=task.due_date,
            project_name=task.project.name,
            priority=task.priority,
        )
        for task in tasks
        if task.assignee_id == current_user.id
    ][:8]

    return DashboardOut(
        total_projects=len(project_ids),
        total_tasks=len(tasks),
        todo_tasks=todo,
        in_progress_tasks=in_progress,
        completed_tasks=completed,
        overdue_tasks=overdue,
        my_tasks=my_tasks,
    )
