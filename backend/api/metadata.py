from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any

from backend.db.database import get_db
from backend.db.models import Class, Subject, Student, User
from backend.api.auth import get_current_user

router = APIRouter(prefix="/metadata", tags=["Metadata"])

@router.get("/classes")
def get_all_classes(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    classes = db.query(Class).all()
    return [{"id": c.id, "class_name": c.class_name, "teacher_name": c.teacher_name} for c in classes]

@router.get("/subjects")
def get_all_subjects(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    subjects = db.query(Subject).all()
    return [{"id": s.id, "subject_name": s.subject_name, "class_id": s.class_id} for s in subjects]

@router.get("/dashboard-stats")
def get_dashboard_kpis(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """
    Returns aggregate stats for teachers/admins or individual highlights for students/parents.
    """
    total_students = db.query(Student).count()
    total_classes = db.query(Class).count()
    
    # Calculate overall average attendance
    status_weights = {"Present": 1.0, "Late": 0.5, "Absent": 0.0}
    
    # In sqlite, we pull all and average
    from backend.db.models import Attendance, Marks
    
    # Fetch attendance stats
    all_att = db.query(Attendance).all()
    if all_att:
        att_pct = (sum(status_weights[a.status] for a in all_att) / len(all_att)) * 100.0
    else:
        att_pct = 100.0
        
    # Fetch marks averages
    all_marks = db.query(Marks).all()
    if all_marks:
        marks_avg = sum((m.marks_obtained / m.max_marks) * 100.0 for m in all_marks) / len(all_marks)
    else:
        marks_avg = 70.0
        
    # Risk count
    high_risk_count = 0
    from backend.ml.predict import prediction_service
    students = db.query(Student).all()
    for s in students:
        pred = prediction_service.predict_student_performance(db, s.id)
        if pred and pred["risk_level"] == "High":
            high_risk_count += 1
            
    return {
        "total_students": total_students,
        "total_classes": total_classes,
        "overall_attendance": round(att_pct, 1),
        "overall_marks_avg": round(marks_avg, 1),
        "high_risk_students": high_risk_count
    }
