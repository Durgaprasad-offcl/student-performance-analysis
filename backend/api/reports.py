from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session

from backend.db.database import get_db
from backend.db.models import User
from backend.api.auth import get_current_user, RoleChecker
from backend.services.reports import generate_student_pdf, generate_class_csv

router = APIRouter(prefix="/reports", tags=["Reports"])

@router.get("/student/{student_id}/pdf")
def export_student_report_card(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # RBAC check - Students/Parents can only download their own reports
    if current_user.role in ["student", "parent"] and current_user.linked_student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this report card"
        )
        
    try:
        pdf_data = generate_student_pdf(db, student_id)
        filename = f"report_card_student_{student_id}.pdf"
        return Response(
            content=pdf_data,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate report card: {str(e)}"
        )

@router.get("/class/{class_id}/csv")
def export_class_summary_csv(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin", "teacher"]))
):
    try:
        csv_data = generate_class_csv(db, class_id)
        filename = f"class_summary_section_{class_id}.csv"
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate CSV: {str(e)}"
        )
