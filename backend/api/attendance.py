from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import date
from pydantic import BaseModel

from backend.db.database import get_db
from backend.db.models import Attendance, Student, Subject, User
from backend.db.schemas import AttendanceOut, AttendanceCreate, AttendanceSummary
from backend.api.auth import get_current_user, RoleChecker

router = APIRouter(prefix="/attendance", tags=["Attendance"])

class AttendanceBulkRequest(BaseModel):
    records: List[AttendanceCreate]

@router.get("/student/{student_id}", response_model=List[AttendanceOut])
def get_student_attendance(
    student_id: int,
    subject_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role in ["student", "parent"] and current_user.linked_student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this student's attendance records"
        )
        
    query = db.query(Attendance).filter(Attendance.student_id == student_id)
    if subject_id:
        query = query.filter(Attendance.subject_id == subject_id)
        
    records = query.all()
    
    out_records = []
    for r in records:
        o = AttendanceOut.from_orm(r)
        o.student_name = r.student.name
        o.subject_name = r.subject.subject_name
        out_records.append(o)
        
    return out_records

@router.get("/class/{class_id}/summary", response_model=List[AttendanceSummary])
def get_class_attendance_summary(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin", "teacher"]))
):
    # Fetch all students in the class
    students = db.query(Student).filter(Student.class_id == class_id).all()
    if not students:
        return []

    summary_list = []
    status_weights = {"Present": 1.0, "Late": 0.5, "Absent": 0.0}

    for student in students:
        records = db.query(Attendance).filter(Attendance.student_id == student.id).all()
        
        total = len(records)
        present = sum(1 for r in records if r.status == "Present")
        absent = sum(1 for r in records if r.status == "Absent")
        late = sum(1 for r in records if r.status == "Late")
        
        # Calculate percentage: (Present + 0.5 * Late) / Total
        weighted_score = sum(status_weights[r.status] for r in records)
        pct = (weighted_score / total) * 100.0 if total > 0 else 100.0 # Default to 100 if no classes yet
        
        summary_list.append(AttendanceSummary(
            student_id=student.id,
            student_name=student.name,
            total_classes=total,
            present_count=present,
            absent_count=absent,
            late_count=late,
            attendance_percentage=round(pct, 2)
        ))

    return summary_list

@router.post("/bulk", status_code=status.HTTP_201_CREATED)
def record_attendance_bulk(
    req: AttendanceBulkRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin", "teacher"]))
):
    for r in req.records:
        # Validate student and subject exist
        student = db.query(Student).filter(Student.id == r.student_id).first()
        subj = db.query(Subject).filter(Subject.id == r.subject_id).first()
        if not student or not subj:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid student ID {r.student_id} or subject ID {r.subject_id}"
            )
            
        # Overwrite if record already exists for this date and subject
        existing = db.query(Attendance).filter(
            Attendance.student_id == r.student_id,
            Attendance.subject_id == r.subject_id,
            Attendance.date == r.date
        ).first()
        
        if existing:
            existing.status = r.status
        else:
            db_att = Attendance(**r.dict())
            db.add(db_att)
            
    db.commit()
    return {"message": f"Successfully logged/updated {len(req.records)} attendance records."}
