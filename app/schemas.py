from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    due_date: date | None = None


class MemberAdd(BaseModel):
    email: EmailStr
    role: str = Field(default="member", pattern="^(admin|member)$")


class ProjectMemberOut(BaseModel):
    membership_id: int
    user_id: int
    name: str
    email: EmailStr
    role: str
    joined_at: datetime


class ProjectSummaryOut(BaseModel):
    total_tasks: int
    completed_tasks: int
    overdue_tasks: int


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str | None
    due_date: date | None
    created_at: datetime
    current_role: str
    summary: ProjectSummaryOut


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=3000)
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")
    due_date: date | None = None
    assignee_id: int | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=3000)
    status: str | None = Field(default=None, pattern="^(todo|in_progress|done)$")
    priority: str | None = Field(default=None, pattern="^(low|medium|high)$")
    due_date: date | None = None
    assignee_id: int | None = None


class TaskOut(BaseModel):
    id: int
    title: str
    description: str | None
    status: str
    priority: str
    due_date: date | None
    project_id: int
    assignee_id: int | None
    assignee_name: str | None
    creator_name: str | None
    created_at: datetime
    updated_at: datetime


class ProjectDetailOut(BaseModel):
    id: int
    name: str
    description: str | None
    due_date: date | None
    created_at: datetime
    current_role: str
    members: list[ProjectMemberOut]
    tasks: list[TaskOut]
    summary: ProjectSummaryOut


class DashboardTaskOut(BaseModel):
    id: int
    title: str
    status: str
    due_date: date | None
    project_name: str
    priority: str


class DashboardOut(BaseModel):
    total_projects: int
    total_tasks: int
    todo_tasks: int
    in_progress_tasks: int
    completed_tasks: int
    overdue_tasks: int
    my_tasks: list[DashboardTaskOut]
