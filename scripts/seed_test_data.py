from datetime import date, timedelta
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import func, select

from app.database import Base, SessionLocal, engine
from app.models import Project, ProjectMembership, Task, User
from app.security import hash_password


def get_or_create_user(db, *, name: str, email: str, password: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user:
        return user

    user = User(name=name, email=email.lower(), password_hash=hash_password(password))
    db.add(user)
    db.flush()
    return user


def get_or_create_project(db, *, name: str, description: str, due_date: date, creator: User) -> Project:
    project = db.scalar(select(Project).where(Project.name == name))
    if project:
        return project

    project = Project(
        name=name,
        description=description,
        due_date=due_date,
        created_by_id=creator.id,
    )
    db.add(project)
    db.flush()
    return project


def ensure_membership(db, *, project: Project, user: User, role: str) -> None:
    membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project.id,
            ProjectMembership.user_id == user.id,
        )
    )
    if membership:
        membership.role = role
        return

    db.add(ProjectMembership(project_id=project.id, user_id=user.id, role=role))


def ensure_task(
    db,
    *,
    project: Project,
    creator: User,
    title: str,
    description: str,
    status: str,
    priority: str,
    due_date: date,
    assignee: User | None,
) -> None:
    existing_task = db.scalar(
        select(Task).where(
            Task.project_id == project.id,
            Task.title == title,
        )
    )
    if existing_task:
        existing_task.description = description
        existing_task.status = status
        existing_task.priority = priority
        existing_task.due_date = due_date
        existing_task.assignee_id = assignee.id if assignee else None
        return

    db.add(
        Task(
            title=title,
            description=description,
            status=status,
            priority=priority,
            due_date=due_date,
            project_id=project.id,
            created_by_id=creator.id,
            assignee_id=assignee.id if assignee else None,
        )
    )


def seed_existing_users_with_demo_access(
    db,
    *,
    users: list[User],
    website_project: Project,
    mobile_project: Project,
    admin: User,
    today: date,
) -> None:
    for user in users:
        ensure_membership(db, project=website_project, user=user, role="member")
        ensure_membership(db, project=mobile_project, user=user, role="member")

        task_name_slug = user.name.strip() or f"user-{user.id}"

        ensure_task(
            db,
            project=website_project,
            creator=admin,
            title=f"{task_name_slug}: Review shared website backlog",
            description="Go through the seeded website tasks, confirm priorities, and add notes for the next standup.",
            status="todo",
            priority="medium",
            due_date=today + timedelta(days=3),
            assignee=user,
        )
        ensure_task(
            db,
            project=mobile_project,
            creator=admin,
            title=f"{task_name_slug}: Update launch checklist",
            description="Validate release blockers, QA readiness, and ownership before the mobile launch sync.",
            status="in_progress",
            priority="high",
            due_date=today + timedelta(days=2),
            assignee=user,
        )


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    today = date.today()

    try:
        admin = get_or_create_user(
            db,
            name="Demo Admin",
            email="admin@taskflow.dev",
            password="password123",
        )
        member_one = get_or_create_user(
            db,
            name="Asha Member",
            email="asha@taskflow.dev",
            password="password123",
        )
        member_two = get_or_create_user(
            db,
            name="Rahul Member",
            email="rahul@taskflow.dev",
            password="password123",
        )

        website_project = get_or_create_project(
            db,
            name="Website Redesign",
            description="Refresh the company site and improve task visibility for the launch team.",
            due_date=today + timedelta(days=21),
            creator=admin,
        )
        mobile_project = get_or_create_project(
            db,
            name="Mobile App Launch",
            description="Coordinate launch prep, QA, and marketing handoff for the first release.",
            due_date=today + timedelta(days=35),
            creator=admin,
        )

        for user, role in [
            (admin, "admin"),
            (member_one, "member"),
            (member_two, "member"),
        ]:
            ensure_membership(db, project=website_project, user=user, role=role)

        for user, role in [
            (admin, "admin"),
            (member_one, "admin"),
            (member_two, "member"),
        ]:
            ensure_membership(db, project=mobile_project, user=user, role=role)

        ensure_task(
            db,
            project=website_project,
            creator=admin,
            title="Finalize homepage wireframe",
            description="Lock the structure, CTA placement, and responsive layout for the new homepage.",
            status="done",
            priority="high",
            due_date=today - timedelta(days=1),
            assignee=member_one,
        )
        ensure_task(
            db,
            project=website_project,
            creator=admin,
            title="Implement dashboard cards",
            description="Build summary cards for tasks, overdue items, and progress status.",
            status="in_progress",
            priority="high",
            due_date=today + timedelta(days=2),
            assignee=member_two,
        )
        ensure_task(
            db,
            project=website_project,
            creator=admin,
            title="Review copy deck",
            description="Validate headings and hero copy before the client demo.",
            status="todo",
            priority="medium",
            due_date=today + timedelta(days=5),
            assignee=member_one,
        )
        ensure_task(
            db,
            project=mobile_project,
            creator=member_one,
            title="Regression test authentication flow",
            description="Check signup, login, logout, and token expiry handling on staging.",
            status="in_progress",
            priority="high",
            due_date=today + timedelta(days=1),
            assignee=member_two,
        )
        ensure_task(
            db,
            project=mobile_project,
            creator=member_one,
            title="Prepare App Store screenshots",
            description="Generate updated screenshots that match the latest onboarding flow.",
            status="todo",
            priority="medium",
            due_date=today + timedelta(days=4),
            assignee=admin,
        )
        ensure_task(
            db,
            project=mobile_project,
            creator=member_one,
            title="Confirm analytics events",
            description="Verify that launch funnel events are firing correctly in production.",
            status="todo",
            priority="low",
            due_date=today - timedelta(days=2),
            assignee=member_two,
        )

        all_users = db.scalars(select(User).order_by(User.id.asc())).all()
        seed_existing_users_with_demo_access(
            db,
            users=all_users,
            website_project=website_project,
            mobile_project=mobile_project,
            admin=admin,
            today=today,
        )

        db.commit()

        summary = {
            "users": db.query(User).count(),
            "projects": db.query(Project).count(),
            "tasks": db.query(Task).count(),
        }
        print("Seeded demo data successfully.")
        print("Login credentials:")
        print("  admin@taskflow.dev / password123")
        print("  asha@taskflow.dev / password123")
        print("  rahul@taskflow.dev / password123")
        print(f"Current totals: {summary}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
