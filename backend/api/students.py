from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.db.database import get_db
from backend.db.models import Student, Class, User
from backend.db.schemas import StudentOut, StudentCreate, StudentUpdate
from backend.api.auth import get_current_user, RoleChecker

router = APIRouter(prefix="/students", tags=["Students"])

@router.get("", response_model=List[StudentOut])
def get_students(
    class_id: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Student)
    
    # If Student or Parent role, they are restricted to seeing only their own details
    if current_user.role in ["student", "parent"]:
        if current_user.linked_student_id:
            query = query.filter(Student.id == current_user.linked_student_id)
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is not linked to any student profile"
            )
    else:
        # Teachers and Admins can filter
        if class_id:
            query = query.filter(Student.class_id == class_id)
        if search:
            query = query.filter(Student.name.ilike(f"%{search}%"))

    students = query.all()
    
    # Map class name into the response schemas
    out_students = []
    for s in students:
        s_out = StudentOut.from_orm(s)
        s_out.class_name = s.classroom.class_name if s.classroom else "No Class"
        out_students.append(s_out)
        
    return out_students

@router.get("/{student_id}", response_model=StudentOut)
def get_student_by_id(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # RBAC check
    if current_user.role in ["student", "parent"] and current_user.linked_student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this student profile"
        )
        
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )
        
    s_out = StudentOut.from_orm(student)
    s_out.class_name = student.classroom.class_name
    return s_out

@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def create_student(
    student_in: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin", "teacher"]))
):
    # Verify class exists
    classroom = db.query(Class).filter(Class.id == student_in.class_id).first()
    if not classroom:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Class with ID {student_in.class_id} does not exist"
        )
        
    student = Student(**student_in.dict())
    db.add(student)
    db.commit()
    db.refresh(student)
    
    s_out = StudentOut.from_orm(student)
    s_out.class_name = classroom.class_name
    return s_out

@router.put("/{student_id}", response_model=StudentOut)
def update_student(
    student_id: int,
    student_in: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin", "teacher"]))
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )
        
    # Apply updates
    update_data = student_in.dict(exclude_unset=True)
    if "class_id" in update_data:
        classroom = db.query(Class).filter(Class.id == update_data["class_id"]).first()
        if not classroom:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Class with ID {update_data['class_id']} does not exist"
            )
            
    for key, value in update_data.items():
        setattr(student, key, value)
        
    db.commit()
    db.refresh(student)
    
    s_out = StudentOut.from_orm(student)
    s_out.class_name = student.classroom.class_name
    return s_out

@router.delete("/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin"]))
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )
        
    db.delete(student)
    db.commit()
    return None
