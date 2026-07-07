import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.db.database import engine, Base, SessionLocal
from backend.db.models import Student
from backend.db.seed import seed_db
from backend.ml.pipeline import run_training_pipeline

# Import API Routers
from backend.api import auth, students, attendance, marks, predictions, reports, models, metadata

app = FastAPI(
    title="AI Student Performance Prediction System API",
    description="Backend API supporting predictive student analysis, grading models, and reports.",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers under /api
app.include_router(auth.router, prefix="/api")
app.include_router(students.router, prefix="/api")
app.include_router(attendance.router, prefix="/api")
app.include_router(marks.router, prefix="/api")
app.include_router(predictions.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(models.router, prefix="/api")
app.include_router(metadata.router, prefix="/api")

# Ensure static files directory exists
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
os.makedirs(frontend_dir, exist_ok=True)

# Mount static folder
app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

@app.get("/")
def read_root():
    """Serves the front-end SPA homepage."""
    index_path = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "AI Student Performance Prediction API is running. Frontend directory is empty."}

@app.on_event("startup")
def startup_event():
    """
    On server startup, verifies database health. If the tables are not created
    or contain no records, automatically seeds synthetic data and triggers 
    model training so that the application is immediately ready to demo.
    """
    print("Verifying database state...")
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # Check if students are present
        student_count = db.query(Student).count()
        if student_count == 0:
            print("Database empty. Commencing automatic synthetic data seeding...")
            seed_db(db)
            print("Database successfully seeded. Commencing ML model training pipeline...")
            run_training_pipeline()
            print("ML pipeline successfully trained and registered.")
        else:
            print(f"Database healthy. Found {student_count} student records.")
    except Exception as e:
        print(f"Database health check error: {e}")
    finally:
        db.close()
