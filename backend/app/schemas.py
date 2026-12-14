import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class AcceptInviteIn(BaseModel):
    token: str = Field(min_length=10)
    name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=10, max_length=200)


class PasswordResetRequestIn(BaseModel):
    email: EmailStr


class PasswordResetConfirmIn(BaseModel):
    token: str
    password: str = Field(min_length=10, max_length=200)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=200)


class InviteIn(BaseModel):
    email: EmailStr
    role: Literal["admin", "staff", "client"]
    name: str = Field(default="", max_length=200)


class SettingsIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    theme: Literal["system", "light", "dark"] | None = None
    exclude_notes_from_ai: bool | None = None
    notification_email: bool | None = None


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    colour: str = Field(default="#0f6e56", min_length=4, max_length=20)


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    category_id: uuid.UUID | None = None
    objectives: str = Field(default="", max_length=20000)
    expected_outcomes: str = Field(default="", max_length=20000)
    start_date: date | None = None
    target_date: date | None = None
    status: Literal["Idea", "Planning", "Active", "On Hold", "Completed", "Cancelled"] = "Idea"
    priority: Literal["Low", "Medium", "High", "Critical"] = "Medium"
    budget: float | None = Field(default=None, ge=0)
    currency: Literal["USD", "ZiG"] = "USD"
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    progress_override: float | None = Field(default=None, ge=0, le=100)


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=20000)
    category_id: uuid.UUID | None = None
    objectives: str | None = Field(default=None, max_length=20000)
    expected_outcomes: str | None = Field(default=None, max_length=20000)
    start_date: date | None = None
    target_date: date | None = None
    status: Literal["Idea", "Planning", "Active", "On Hold", "Completed", "Cancelled"] | None = None
    priority: Literal["Low", "Medium", "High", "Critical"] | None = None
    budget: float | None = Field(default=None, ge=0)
    currency: Literal["USD", "ZiG"] | None = None
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    progress_override: float | None = Field(default=None, ge=0, le=100)
    clear_progress_override: bool = False
    clear_category: bool = False
    clear_budget: bool = False
    clear_tax_rate: bool = False


class MemberIn(BaseModel):
    user_id: uuid.UUID
    access: Literal["staff", "client"]


class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=20000)


class MilestoneIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_date: date | None = None
    status: Literal["Not Started", "In Progress", "Done"] = "Not Started"


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    notes: str = Field(default="", max_length=20000)
    project_id: uuid.UUID | None = None
    milestone_id: uuid.UUID | None = None
    assignee_id: uuid.UUID | None = None
    priority: Literal["Low", "Medium", "High", "Critical"] = "Medium"
    status: Literal["To Do", "In Progress", "Under Review", "Completed"] = "To Do"
    start_date: date | None = None
    due_date: date | None = None
    estimate_minutes: int | None = Field(default=None, ge=0, le=100000)
    tags: list[str] = Field(default_factory=list)


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    notes: str | None = None
    project_id: uuid.UUID | None = None
    milestone_id: uuid.UUID | None = None
    assignee_id: uuid.UUID | None = None
    priority: Literal["Low", "Medium", "High", "Critical"] | None = None
    status: Literal["To Do", "In Progress", "Under Review", "Completed"] | None = None
    start_date: date | None = None
    due_date: date | None = None
    estimate_minutes: int | None = Field(default=None, ge=0, le=100000)
    tags: list[str] | None = None
    clear_project: bool = False
    clear_due_date: bool = False
    clear_start_date: bool = False
    clear_assignee: bool = False


class StatusIn(BaseModel):
    status: Literal["To Do", "In Progress", "Under Review", "Completed"]


class ConversationIn(BaseModel):
    title: str = Field(default="New conversation", max_length=200)
    scope_type: Literal["project"] | None = None
    scope_id: uuid.UUID | None = None


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class RecommendationPatch(BaseModel):
    output_text: str = Field(min_length=1, max_length=50000)


class AnalyseIn(BaseModel):
    entity_type: Literal["project"]
    entity_id: uuid.UUID
