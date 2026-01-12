from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

# ===== Auth Schemas =====
class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = "student"  # student, teacher, admin


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str


# ===== User Schemas =====
class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None


# ===== Assignment Schemas =====
class AssignmentCreate(BaseModel):
    subject: str
    title: str
    description: Optional[str] = None
    due_date: Optional[datetime] = None


class AssignmentResponse(BaseModel):
    id: int
    student_id: int
    subject: str
    title: str
    description: Optional[str]
    due_date: Optional[datetime] = None
    file_url: str
    status: str
    score: Optional[int]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AssignmentUpdate(BaseModel):
    description: Optional[str] = None


class AssignmentGrade(BaseModel):
    score: int
    feedback: Optional[str] = None


# ===== Comment Schemas =====
class CommentCreate(BaseModel):
    comment: str


class CommentResponse(BaseModel):
    id: int
    assignment_id: int
    teacher_id: int
    comment: str
    created_at: datetime

    class Config:
        from_attributes = True
