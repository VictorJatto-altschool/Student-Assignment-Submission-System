from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile, Query, Form
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Assignment, AssignmentComment
from app.shemas import (
    AssignmentCreate,
    AssignmentResponse,
    AssignmentUpdate,
    AssignmentGrade,
    CommentResponse,
    CommentCreate,
)
from app.routes.user import get_current_user
import os
from datetime import datetime

router = APIRouter(prefix="/assignments", tags=["assignments"])


@router.post("/submit")
async def submit_assignment(
    subject: str = Form(...),
    title: str = Form(...),
    description: str | None = Form(None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Submit an assignment (students only)"""
    
    # Check if user is student
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can submit assignments",
        )
    
    # Create uploads directory if not exists
    upload_dir = os.getenv("UPLOAD_FOLDER", "uploads")
    if not os.path.exists(upload_dir):
        os.makedirs(upload_dir)
    
    # Save file
    safe_name = os.path.basename(file.filename)
    file_path = os.path.join(upload_dir, f"{current_user.id}_{safe_name}")
    with open(file_path, "wb") as f:
        f.write(await file.read())
    
    # Create assignment record
    assignment = Assignment(
        student_id=current_user.id,
        subject=subject,
        title=title,
        description=description,
        file_url=file_path,
        status="submitted",
    )
    
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    
    return {
        "message": "Assignment submitted successfully",
        "assignment_id": assignment.id,
    }


@router.get("/mine", response_model=list[AssignmentResponse])
def get_my_assignments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    """Get student's own assignments"""
    
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only students can view their assignments",
        )
    
    skip = (page - 1) * limit
    assignments = db.query(Assignment).filter(
        Assignment.student_id == current_user.id
    ).offset(skip).limit(limit).all()
    
    return assignments


@router.get("/", response_model=list[AssignmentResponse])
def get_all_assignments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    student_id: int = Query(None),
    subject: str = Query(None),
    status: str = Query(None),
    from_date: datetime | None = Query(None),
    to_date: datetime | None = Query(None),
    sort: str | None = Query(None, description="e.g. created_at or -created_at"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    """Get all assignments (teachers/admins only)"""
    
    if current_user.role not in ["teacher", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers/admins can view all assignments",
        )
    
    skip = (page - 1) * limit
    query = db.query(Assignment)
    
    # Apply filters
    if student_id:
        query = query.filter(Assignment.student_id == student_id)
    if subject:
        query = query.filter(Assignment.subject.ilike(f"%{subject}%"))
    if status:
        query = query.filter(Assignment.status == status)
    if from_date:
        query = query.filter(Assignment.created_at >= from_date)
    if to_date:
        query = query.filter(Assignment.created_at <= to_date)

    # Sorting
    if sort:
        desc = sort.startswith("-")
        field = sort[1:] if desc else sort
        if field == "created_at":
            query = query.order_by(Assignment.created_at.desc() if desc else Assignment.created_at.asc())
        elif field == "updated_at":
            query = query.order_by(Assignment.updated_at.desc() if desc else Assignment.updated_at.asc())
    
    assignments = query.offset(skip).limit(limit).all()
    return assignments


@router.get("/{assignment_id}", response_model=AssignmentResponse)
def get_assignment(
    assignment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get assignment by ID"""
    
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found",
        )
    
    # Check access: student can view only their own, teachers/admins can view all
    if current_user.role == "student" and assignment.student_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to view this assignment",
        )
    
    return assignment


@router.patch("/{assignment_id}", response_model=AssignmentResponse)
async def update_assignment(
    assignment_id: int,
    update_data: AssignmentUpdate,
    file: UploadFile = File(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update assignment (student owner only, before grading)"""
    
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found",
        )
    
    # Check access
    if current_user.id != assignment.student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update your own assignments",
        )
    
    # Check status
    if assignment.status == "graded":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot update graded assignments",
        )
    
    # Update fields
    if update_data.description:
        assignment.description = update_data.description
    
    if file:
        upload_dir = os.getenv("UPLOAD_FOLDER", "uploads")
        if not os.path.exists(upload_dir):
            os.makedirs(upload_dir)

        safe_name = os.path.basename(file.filename)
        file_path = os.path.join(upload_dir, f"{current_user.id}_{safe_name}")
        with open(file_path, "wb") as f:
            f.write(await file.read())
        assignment.file_url = file_path
    
    db.commit()
    db.refresh(assignment)
    return assignment


@router.post("/{assignment_id}/comment")
def add_comment(
    assignment_id: int,
    comment_data: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add comment to assignment (teacher only)"""
    
    if current_user.role != "teacher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers can add comments",
        )
    
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found",
        )
    
    comment = AssignmentComment(
        assignment_id=assignment_id,
        teacher_id=current_user.id,
        comment=comment_data.comment,
    )
    
    db.add(comment)
    db.commit()
    db.refresh(comment)
    
    return {
        "message": "Comment added successfully",
        "comment_id": comment.id,
    }


@router.post("/{assignment_id}/grade")
def grade_assignment(
    assignment_id: int,
    grade_data: AssignmentGrade,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Grade assignment (teacher only)"""
    
    if current_user.role != "teacher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers can grade assignments",
        )
    
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found",
        )
    
    # Validate score
    if not (0 <= grade_data.score <= 100):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Score must be between 0 and 100",
        )
    
    assignment.score = grade_data.score
    assignment.status = "graded"
    
    # Add grade comment if provided
    if grade_data.feedback:
        comment = AssignmentComment(
            assignment_id=assignment_id,
            teacher_id=current_user.id,
            comment=f"Feedback: {grade_data.feedback}",
        )
        db.add(comment)
    
    db.commit()
    db.refresh(assignment)
    
    return {
        "message": "Assignment graded successfully",
        "assignment_id": assignment.id,
        "score": assignment.score,
    }


@router.patch("/{assignment_id}/status")
def update_assignment_status(
    assignment_id: int,
    new_status: str = Query(..., pattern="^(submitted|reviewed|graded)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update assignment status (teacher/admin only)"""
    
    if current_user.role not in ["teacher", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers/admins can update status",
        )
    
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found",
        )
    
    assignment.status = new_status
    db.commit()
    db.refresh(assignment)
    
    return {
        "message": f"Assignment status updated to {new_status}",
        "assignment_id": assignment.id,
    }
