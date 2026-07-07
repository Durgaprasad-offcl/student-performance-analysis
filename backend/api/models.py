from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session

from backend.db.database import get_db
from backend.db.models import ModelRegistry, User
from backend.db.schemas import ModelRegistryOut
from backend.api.auth import RoleChecker
from backend.ml.pipeline import run_training_pipeline

router = APIRouter(prefix="/models", tags=["Model Registry"])

@router.get("", response_model=List[ModelRegistryOut])
def get_model_registry(
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin", "teacher"]))
):
    models = db.query(ModelRegistry).order_by(ModelRegistry.trained_on.desc()).all()
    return models

@router.post("/retrain", status_code=status.HTTP_200_OK)
def retrain_models(
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["admin"]))
):
    """
    Triggers model training for all academic predictions (regression, classification, clustering).
    Re-evaluates features and registers the newly trained models.
    """
    try:
        run_training_pipeline()
        
        # Load newly activated models
        active_models = db.query(ModelRegistry).filter(ModelRegistry.is_active == True).all()
        
        models_summary = []
        for m in active_models:
            models_summary.append({
                "model_type": m.model_type,
                "algorithm": m.algorithm,
                "trained_on": m.trained_on,
                "metrics": m.metrics
            })
            
        return {
            "status": "success",
            "message": "All models retrained and registered successfully.",
            "active_models": models_summary
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute training pipeline: {str(e)}"
        )
