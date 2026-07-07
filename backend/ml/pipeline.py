import os
import pickle
import datetime
import json
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, f1_score, accuracy_score, silhouette_score
from xgboost import XGBRegressor, XGBClassifier

from backend.db.models import ModelRegistry, Student, Marks, Attendance, Subject
from backend.db.database import SessionLocal

MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(MODELS_DIR, exist_ok=True)

def load_ml_data(db: Session):
    # 1. Fetch Marks
    marks_query = db.query(Marks).all()
    if not marks_query:
        return None, None

    # Load marks into DataFrame
    marks_df = pd.DataFrame([{
        "student_id": m.student_id,
        "subject_id": m.subject_id,
        "exam_type": m.exam_type,
        "marks_obtained": m.marks_obtained,
        "max_marks": m.max_marks,
        "percentage": (m.marks_obtained / m.max_marks) * 100.0
    } for m in marks_query])

    # 2. Fetch Attendance and calculate per student-subject attendance percentage
    att_query = db.query(Attendance).all()
    if not att_query:
        return None, None

    att_df = pd.DataFrame([{
        "student_id": a.student_id,
        "subject_id": a.subject_id,
        "status": a.status
    } for a in att_query])

    # Calculate attendance %
    # Present = 1.0, Late = 0.5, Absent = 0.0
    status_weights = {"Present": 1.0, "Late": 0.5, "Absent": 0.0}
    att_df["weight"] = att_df["status"].map(status_weights)
    
    att_grouped = att_df.groupby(["student_id", "subject_id"]).agg(
        total_classes=("weight", "count"),
        attended_score=("weight", "sum")
    ).reset_index()
    att_grouped["attendance_percentage"] = (att_grouped["attended_score"] / att_grouped["total_classes"]) * 100.0

    return marks_df, att_grouped

def prepare_features(marks_df, att_df):
    # We want to predict final exam scores using Unit Test and Mid Term marks
    # Pivot marks_df to get exams side-by-side
    pivot_marks = marks_df.pivot_table(
        index=["student_id", "subject_id"], 
        columns="exam_type", 
        values="percentage"
    ).reset_index()

    # Ensure all required exams exist
    required_cols = ["Unit Test", "Mid Term", "Final Exam"]
    for col in required_cols:
        if col not in pivot_marks.columns:
            pivot_marks[col] = np.nan

    # Merge with attendance
    data = pd.merge(pivot_marks, att_df[["student_id", "subject_id", "attendance_percentage"]], on=["student_id", "subject_id"], how="inner")
    
    # Drop rows without a Final Exam (the target variable)
    data = data.dropna(subset=["Final Exam"])
    
    # Impute missing Unit Test or Mid Term marks with overall median
    ut_median = data["Unit Test"].median() if not data["Unit Test"].isna().all() else 60.0
    mt_median = data["Mid Term"].median() if not data["Mid Term"].isna().all() else 60.0
    data["Unit Test"] = data["Unit Test"].fillna(ut_median)
    data["Mid Term"] = data["Mid Term"].fillna(mt_median)
    data["attendance_percentage"] = data["attendance_percentage"].fillna(80.0)

    # Engineer Features
    # Feature 1: Previous exams average
    data["prev_avg_marks"] = (data["Unit Test"] + data["Mid Term"]) / 2.0
    # Feature 2: Trend (Mid Term - Unit Test) showing trajectory
    data["marks_trend"] = data["Mid Term"] - data["Unit Test"]
    # Feature 3: Interaction between attendance and average grade
    data["attendance_grade_interaction"] = (data["attendance_percentage"] / 100.0) * data["prev_avg_marks"]

    return data

def train_grade_regression(data, db: Session):
    print("Training Grade Prediction (Regression) Models...")
    
    # Features & Target
    feature_cols = ["attendance_percentage", "Unit Test", "Mid Term", "prev_avg_marks", "marks_trend", "attendance_grade_interaction"]
    X = data[feature_cols]
    y = data["Final Exam"]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    models = {
        "Linear Regression": LinearRegression(),
        "Random Forest Regressor": RandomForestRegressor(n_estimators=100, random_state=42),
        "XGBoost Regressor": XGBRegressor(n_estimators=100, random_state=42, max_depth=4)
    }

    best_model_name = None
    best_model = None
    best_rmse = float("inf")
    model_metrics = {}

    for name, model in models.items():
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        rmse = np.sqrt(mean_squared_error(y_test, preds))
        mae = np.mean(np.abs(y_test - preds))
        model_metrics[name] = {"RMSE": float(rmse), "MAE": float(mae)}
        print(f"  {name} - RMSE: {rmse:.4f}, MAE: {mae:.4f}")

        if rmse < best_rmse:
            best_rmse = rmse
            best_model_name = name
            best_model = model

    # Save best model
    model_path = os.path.join(MODELS_DIR, "grade_model.pkl")
    with open(model_path, "wb") as f:
        pickle.dump(best_model, f)

    # Deactivate older models of same type
    db.query(ModelRegistry).filter(ModelRegistry.model_type == "grade").update({"is_active": False})
    
    # Save to registry
    registry_entry = ModelRegistry(
        model_type="grade",
        algorithm=best_model_name,
        metrics={
            "best_rmse": best_rmse,
            "comparison": model_metrics,
            "feature_importance": dict(zip(feature_cols, best_model.feature_importances_.tolist())) if hasattr(best_model, "feature_importances_") else {}
        },
        is_active=True,
        file_path=model_path
    )
    db.add(registry_entry)
    db.commit()
    print(f"Registered {best_model_name} as the active Grade Predictor model.")

def train_pass_fail_classification(data, db: Session):
    print("Training Pass/Fail Prediction (Classification) Models...")

    # Pass cutoff is 40%
    data["is_pass"] = (data["Final Exam"] >= 40.0).astype(int)
    
    feature_cols = ["attendance_percentage", "Unit Test", "Mid Term", "prev_avg_marks", "marks_trend", "attendance_grade_interaction"]
    X = data[feature_cols]
    y = data["is_pass"]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    models = {
        "Logistic Regression": LogisticRegression(random_state=42),
        "Random Forest Classifier": RandomForestClassifier(n_estimators=100, random_state=42),
        "XGBoost Classifier": XGBClassifier(n_estimators=100, random_state=42, max_depth=4)
    }

    best_model_name = None
    best_model = None
    best_f1 = -1.0
    model_metrics = {}

    for name, model in models.items():
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        acc = accuracy_score(y_test, preds)
        f1 = f1_score(y_test, preds)
        model_metrics[name] = {"Accuracy": float(acc), "F1": float(f1)}
        print(f"  {name} - Accuracy: {acc:.4f}, F1: {f1:.4f}")

        if f1 > best_f1:
            best_f1 = f1
            best_model_name = name
            best_model = model

    model_path = os.path.join(MODELS_DIR, "pass_fail_model.pkl")
    with open(model_path, "wb") as f:
        pickle.dump(best_model, f)

    db.query(ModelRegistry).filter(ModelRegistry.model_type == "pass_fail").update({"is_active": False})

    registry_entry = ModelRegistry(
        model_type="pass_fail",
        algorithm=best_model_name,
        metrics={
            "best_f1": best_f1,
            "comparison": model_metrics,
            "feature_importance": dict(zip(feature_cols, best_model.feature_importances_.tolist())) if hasattr(best_model, "feature_importances_") else {}
        },
        is_active=True,
        file_path=model_path
    )
    db.add(registry_entry)
    db.commit()
    print(f"Registered {best_model_name} as the active Pass/Fail Classifier model.")

def train_student_clustering(db: Session):
    print("Training Student Behavior Clustering (K-Means)...")

    # Group data by student to extract behavioral dimensions
    # Features: overall average marks, marks volatility (standard deviation), average attendance percentage, and marks trend
    marks_query = db.query(Marks).all()
    att_query = db.query(Attendance).all()
    
    if not marks_query or not att_query:
        print("Insufficient data for clustering.")
        return

    # Marks aggregation
    m_df = pd.DataFrame([{
        "student_id": m.student_id,
        "percentage": (m.marks_obtained / m.max_marks) * 100.0
    } for m in marks_query])
    
    m_grouped = m_df.groupby("student_id").agg(
        avg_marks=("percentage", "mean"),
        marks_std=("percentage", "std")
    ).reset_index()
    m_grouped["marks_std"] = m_grouped["marks_std"].fillna(0.0) # Handle single exam edge case

    # Attendance aggregation
    status_weights = {"Present": 1.0, "Late": 0.5, "Absent": 0.0}
    a_df = pd.DataFrame([{
        "student_id": a.student_id,
        "weight": status_weights[a.status]
    } for a in att_query])
    
    a_grouped = a_df.groupby("student_id").agg(
        total=("weight", "count"),
        score=("weight", "sum")
    ).reset_index()
    a_grouped["avg_attendance"] = (a_grouped["score"] / a_grouped["total"]) * 100.0

    # Merge
    cluster_data = pd.merge(m_grouped, a_grouped[["student_id", "avg_attendance"]], on="student_id", how="inner")
    
    if len(cluster_data) < 4:
        print("Not enough students to form 4 clusters.")
        return

    X = cluster_data[["avg_marks", "marks_std", "avg_attendance"]]

    # Standardize
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Train K-Means
    kmeans = KMeans(n_clusters=4, random_state=42, n_init=10)
    cluster_labels = kmeans.fit_predict(X_scaled)
    
    silhouette = float(silhouette_score(X_scaled, cluster_labels))
    print(f"  K-Means Silhouette Score: {silhouette:.4f}")

    # Map clusters to profiles logically based on cluster centers
    # Center components: [avg_marks, marks_std, avg_attendance]
    centers = scaler.inverse_transform(kmeans.cluster_centers_)
    
    # We assign labels based on centroids:
    # Top average marks & attendance -> Consistent Achievers
    # Lowest marks & attendance -> Underachieving / At-Risk
    # High standard deviation/volatility -> Inconsistent
    # Moderate grades & attendance -> Effort-Driven / Improving
    cluster_mapping = {}
    
    # Sort indexes by avg_marks (ascending)
    sorted_by_marks = np.argsort(centers[:, 0]) # array of indices e.g. [2, 1, 0, 3]
    
    # Lowest marks is generally "Underachieving / At-Risk"
    cluster_mapping[sorted_by_marks[0]] = "Underachieving / At-Risk"
    # Highest marks is "Consistent Achievers"
    cluster_mapping[sorted_by_marks[3]] = "Consistent Achievers"
    
    # Remaining two: compare standard deviation (index 1 in features)
    std_rem1 = centers[sorted_by_marks[1], 1]
    std_rem2 = centers[sorted_by_marks[2], 1]
    
    if std_rem1 > std_rem2:
        cluster_mapping[sorted_by_marks[1]] = "Inconsistent"
        cluster_mapping[sorted_by_marks[2]] = "Effort-Driven / Improving"
    else:
        cluster_mapping[sorted_by_marks[1]] = "Effort-Driven / Improving"
        cluster_mapping[sorted_by_marks[2]] = "Inconsistent"

    # Save K-Means model, scaler, and mapping
    model_path = os.path.join(MODELS_DIR, "clustering_model.pkl")
    clustering_bundle = {
        "kmeans": kmeans,
        "scaler": scaler,
        "mapping": cluster_mapping
    }
    with open(model_path, "wb") as f:
        pickle.dump(clustering_bundle, f)

    db.query(ModelRegistry).filter(ModelRegistry.model_type == "clustering").update({"is_active": False})

    registry_entry = ModelRegistry(
        model_type="clustering",
        algorithm="K-Means (K=4)",
        metrics={
            "silhouette_score": silhouette,
            "centroids": centers.tolist(),
            "mapping": {str(k): v for k, v in cluster_mapping.items()}
        },
        is_active=True,
        file_path=model_path
    )
    db.add(registry_entry)
    db.commit()
    print("Registered K-Means bundle as the active Clustering model.")

def run_training_pipeline():
    db = SessionLocal()
    try:
        marks_df, att_df = load_ml_data(db)
        if marks_df is None or att_df is None or len(marks_df) == 0:
            print("No data in database to train models. Please seed the DB first.")
            return
        
        prepared_data = prepare_features(marks_df, att_df)
        if len(prepared_data) == 0:
            print("No matching student records with final exam scores to train on.")
            return

        train_grade_regression(prepared_data, db)
        train_pass_fail_classification(prepared_data, db)
        train_student_clustering(db)
        print("ML Training Pipeline completed successfully!")
    finally:
        db.close()

if __name__ == "__main__":
    run_training_pipeline()
