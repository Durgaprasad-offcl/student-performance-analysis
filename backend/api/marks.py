from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from backend.db.database import get_db
from backend.db.models import Marks, Student, Subject, User
from backend.db.schemas import MarksOut, MarksCreate, MarksSummary
from backend.api.auth import get_current_user, RoleChecker

router = APIRouter(prefix="/marks", tags=["Marks"])

class MarksBulkRequest(BaseModel):
    records: List[MarksCreate]

@router.get("/student/{student_id}", response_model=List[MarksOut])
def get_student_marks(
    student_id: int,
    subject_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role in ["student", "parent"] and current_user.linked_student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this student's grade records"
        )
        
    query = db.query(Marks).filter(Marks.student_id == student_id)
    if subject_id:
        query = query.filter(Marks.subject_id == subject_id)
        
    records = query.all()
    
    out_records = []
    for r in records:
        o = MarksOut.from_orm(r)
        o.student_name = r.student.name
        o.subject_name = r.subject.subject_name
        out_records.append(o)
        
    return out_records

@router.get("/class/{class_id}/summary", response_model=List[MarksSummary])
def get_class_marks_summary(
    class_id: int,
    subject_id: Optional[int] = None,
    exam_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin", "teacher"]))
):
    # Retrieve students of class
    students = db.query(Student).filter(Student.class_id == class_id).all()
    if not students:
        return []

    s_ids = [s.id for s in students]
    query = db.query(Marks).filter(Marks.student_id.in_(s_ids))
    
    if subject_id:
        query = query.filter(Marks.subject_id == subject_id)
    if exam_type:
        query = query.filter(Marks.exam_type == exam_type)
        
    records = query.all()
    
    out_summary = []
    for r in records:
        out_summary.append(MarksSummary(
            student_id=r.student_id,
            student_name=r.student.name,
            subject_name=r.subject.subject_name,
            exam_type=r.exam_type,
            marks_obtained=r.marks_obtained,
            max_marks=r.max_marks,
            percentage=round((r.marks_obtained / r.max_marks) * 100.0, 2)
        ))
        
    return out_summary

@router.post("/bulk", status_code=status.HTTP_201_CREATED)
def record_marks_bulk(
    req: MarksBulkRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin", "teacher"]))
):
    for r in req.records:
        student = db.query(Student).filter(Student.id == r.student_id).first()
        subj = db.query(Subject).filter(Subject.id == r.subject_id).first()
        if not student or not subj:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid student ID {r.student_id} or subject ID {r.subject_id}"
            )
            
        # Overwrite if marks already exists for this subject, date and exam_type
        existing = db.query(Marks).filter(
            Marks.student_id == r.student_id,
            Marks.subject_id == r.subject_id,
            Marks.exam_type == r.exam_type,
            Marks.date == r.date
        ).first()
        
        if existing:
            existing.marks_obtained = r.marks_obtained
            existing.max_marks = r.max_marks
        else:
            db_marks = Marks(**r.dict())
            db.add(db_marks)
            
    db.commit()
    return {"message": f"Successfully logged/updated {len(req.records)} marks entries."}
