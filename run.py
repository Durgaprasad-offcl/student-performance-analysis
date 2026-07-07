import argparse
import sys
import uvicorn
from backend.db.database import SessionLocal
from backend.db.seed import seed_db
from backend.ml.pipeline import run_training_pipeline

def main():
    parser = argparse.ArgumentParser(description="AI Student Performance Prediction System Runner")
    parser.add_argument("--seed", action="store_true", help="Initialize and seed database with synthetic data")
    parser.add_argument("--train", action="store_true", help="Run the ML training pipeline and register active models")
    parser.add_argument("--serve", action="store_true", help="Start the FastAPI web server")
    parser.add_argument("--port", type=int, default=8000, help="Port to serve the application on (default: 8000)")
    
    args = parser.parse_args()

    # If no argument is provided, default to starting the server
    if not (args.seed or args.train or args.serve):
        args.serve = True

    if args.seed:
        print("Starting Database Seeding...")
        db = SessionLocal()
        try:
            seed_db(db)
        finally:
            db.close()
        print("Database Seeding Completed.")

    if args.train:
        print("Starting ML Model Training...")
        run_training_pipeline()
        print("ML Model Training Completed.")

    if args.serve:
        print(f"Starting FastAPI Server on http://127.0.0.1:{args.port} ...")
        # uvicorn.run("module:app") expects string reference for hot-reloads
        uvicorn.run("backend.main:app", host="127.0.0.1", port=args.port, reload=True)

if __name__ == "__main__":
    main()
