import numpy as np
import pandas as pd
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from backend.db.database import get_db
from backend.db.models import Student, Class, User, Subject, Marks, Attendance
from backend.db.schemas import StudentPredictionOut
from backend.api.auth import get_current_user, RoleChecker
from backend.ml.predict import prediction_service
from backend.ml.explain import generate_explanation_chart
from backend.services.notifications import send_early_warning_alert

router = APIRouter(prefix="/predictions", tags=["AI Predictions"])

@router.get("/student/{student_id}", response_model=Dict[str, Any])
def get_student_prediction(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # RBAC check
    if current_user.role in ["student", "parent"] and current_user.linked_student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to these prediction metrics"
        )
        
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )

    res = prediction_service.predict_student_performance(db, student_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not generate prediction due to insufficient historical records"
        )

    # If risk is high, trigger notification alert to parent/guardian
    # In production, we'd throttle this so it sends once per exam/month, but for demo we fire and log it!
    if res["risk_level"] == "High":
        send_early_warning_alert(
            student_name=student.name,
            class_name=student.classroom.class_name,
            guardian_name=student.guardian_name,
            guardian_email=student.guardian_email,
            risk_score=res["risk_score"],
            risk_level=res["risk_level"],
            recommendations=res["recommendations"]
        )

    # Attach explanation base64 charts
    explained_subjects = []
    for expl in res["explanations"]:
        chart_b64 = generate_explanation_chart(expl["contributions"], expl["subject_name"])
        explained_subjects.append({
            "subject_id": expl["subject_id"],
            "subject_name": expl["subject_name"],
            "base_value": expl["base_value"],
            "predicted_grade": expl["predicted_grade"],
            "contributions": expl["contributions"],
            "chart_image": chart_b64
        })
        
    res["explanations"] = explained_subjects
    return res

@router.get("/class/{class_id}/toppers", response_model=List[Dict[str, Any]])
def get_class_toppers(
    class_id: int,
    top_n: int = 5,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    toppers = prediction_service.get_toppers_list(db, class_id, top_n)
    return toppers

@router.get("/class/{class_id}/analytics")
def get_class_analytics(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    classroom = db.query(Class).filter(Class.id == class_id).first()
    if not classroom:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Class not found"
        )
        
    students = classroom.students
    if not students:
        return {
            "avg_attendance": 0,
            "avg_predicted_grade": 0,
            "overall_pass_rate": 0,
            "risk_levels": {"High": 0, "Medium": 0, "Low": 0},
            "clusters": {"Consistent Achievers": 0, "Effort-Driven / Improving": 0, "Inconsistent": 0, "Underachieving / At-Risk": 0},
            "correlation_coefficient": 0
        }

    overall_att_list = []
    overall_pred_grade_list = []
    overall_pass_prob_list = []
    
    risk_counts = {"High": 0, "Medium": 0, "Low": 0}
    cluster_counts = {
        "Consistent Achievers": 0,
        "Effort-Driven / Improving": 0,
        "Inconsistent": 0,
        "Underachieving / At-Risk": 0
    }
    
    # Statistical correlation arrays
    correlation_att = []
    correlation_marks = []

    for s in students:
        res = prediction_service.predict_student_performance(db, s.id)
        if res:
            overall_att_list.append(res["attendance_percentage"])
            overall_pred_grade_list.append(res["predicted_grade"])
            overall_pass_prob_list.append(res["pass_probability"])
            
            risk_counts[res["risk_level"]] += 1
            cluster_counts[res["learning_cluster"]] = cluster_counts.get(res["learning_cluster"], 0) + 1
            
            # Extract data points for correlation
            for subj in res["subject_details"]:
                if subj["final_exam_marks"] is not None:
                    correlation_att.append(subj["attendance_percentage"])
                    correlation_marks.append(subj["final_exam_marks"])

    # Compute correlation coefficient (Pearson r)
    correlation_coefficient = 0.0
    if len(correlation_att) > 1 and len(correlation_marks) > 1:
        try:
            r = np.corrcoef(correlation_att, correlation_marks)[0, 1]
            if not np.isnan(r):
                correlation_coefficient = float(r)
        except Exception:
            pass

    return {
        "avg_attendance": round(float(np.mean(overall_att_list)), 2) if overall_att_list else 0.0,
        "avg_predicted_grade": round(float(np.mean(overall_pred_grade_list)), 2) if overall_pred_grade_list else 0.0,
        "overall_pass_rate": round(float(np.mean(overall_pass_prob_list)) * 100.0, 2) if overall_pass_prob_list else 0.0,
        "risk_levels": risk_counts,
        "clusters": cluster_counts,
        "correlation_coefficient": round(correlation_coefficient, 3),
        "total_students": len(students)
    }
