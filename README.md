# Performance.AI — Academic Analytics & Predictive Insight Engine

Performance.AI is an AI-powered Student Performance Prediction and Analytics Platform. It is designed to assist administrators, teachers, parents, and students by providing real-time academic analysis, predicting final exam results, classifying risk categories using Machine Learning, and offering early warning alerts for students in need of academic support.

---

## 🚀 Key Features

*   **Role-Based Access Control (RBAC)**: Custom views and permissions for **Administrators**, **Teachers**, **Students**, and **Parents**.
*   **Predictive AI Engine**: 
    *   **Grade Regression (XGBoost/Random Forest)**: Predicts final exam percentages using Unit Test and Mid-Term scores.
    *   **Pass/Fail Classification**: Calculates the probability of a student passing or failing.
    *   **Student Clustering (K-Means)**: Groups students into behavioral clusters (e.g., High-Performers, Consistent Achievers, At-Risk) based on performance and attendance.
*   **Explainable AI (XAI)**: Visualizes feature contributions (using Matplotlib) showing why a student is predicted to get a certain grade.
*   **Automated Data Seeding & Model Training**: On initial startup, the backend automatically seeds synthetic data and triggers model training if the database is empty.
*   **Early Warning Alerts**: Automatic email notifications triggered for parents/guardians when a student is predicted to be at high risk.
*   **Academic Report Exports**: Generates stylized PDF profile summaries (using ReportLab) and CSV reports.

---

## 🛠️ Technology Stack

### Backend
*   **FastAPI**: High-performance API core.
*   **SQLAlchemy**: ORM for database modeling and query execution.
*   **SQLite**: Lightweight SQL relational database.
*   **Uvicorn**: ASGI web server implementation.

### Machine Learning
*   **scikit-learn**: K-Means clustering, preprocessing, and metrics validation.
*   **XGBoost**: Gradient boosted trees for regression and classification.
*   **Pandas & NumPy**: Data processing and feature engineering.
*   **Matplotlib**: Generates explanation charts in base64 format for frontend rendering.

### Frontend
*   **Vanilla HTML & CSS**: Custom premium styling with Glassmorphism aesthetic and responsive flexbox/grid layout.
*   **Vanilla JavaScript**: Core logic for API calls, state management, SPA routing, and RBAC visibility.
*   **ApexCharts**: Rich, interactive visualizations for dashboards, trends, and cluster analyses.
*   **FontAwesome**: Icon library.

### Reporting
*   **ReportLab**: Dynamic, print-ready PDF styling and generation.

---

## 📁 Repository Structure

```
student_performance_analysis/
├── backend/
│   ├── api/                   # FastAPI route controllers (Auth, Students, predictions, etc.)
│   ├── db/                    # DB connections, models, schemas, and seeding
│   ├── logs/                  # Application runtime logs
│   ├── ml/                    # ML pipeline, prediction service, and saved models (.pkl)
│   ├── services/              # Reports (PDF/CSV) and notification systems
│   └── main.py                # FastAPI entry point & automatic database seed/train check
├── frontend/
│   ├── app.js                 # Frontend SPA logic, dashboard charts, and API integrations
│   ├── index.html             # UI layout and components
│   └── style.css              # Custom styling (Glassmorphism layout)
├── .gitignore                 # Standard ignore file for environment, databases, and logs
├── requirements.txt           # Python library dependencies
└── run.py                     # Unified CLI runner for serving, seeding, and training
```

---

## ⚙️ Installation & Running Locally

### 1. Prerequisites
Ensure you have **Python 3.10+** installed on your machine.

### 2. Clone and Navigate to the Repository
```bash
git clone https://github.com/Durgaprasad-offcl/student-performance-analysis.git
cd student-performance-analysis
```

### 3. Setup Virtual Environment
Create and activate a Python virtual environment:

**Windows (PowerShell)**:
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux / macOS**:
```bash
python -m venv venv
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Run the Application
Start the FastAPI server:
```bash
python run.py
```
*Note: On initial startup, if the database file is missing or empty, the application will automatically seed the database and train the machine learning models before serving the API.*

To manually trigger seeding or model training, use the respective flags:
*   **Seed the Database**: `python run.py --seed`
*   **Train/Retrain ML Models**: `python run.py --train`
*   **Start the Web Server**: `python run.py --serve` (default port is `8000`)

Access the frontend dashboard at: **[http://localhost:8000](http://localhost:8000)**

---

## 🔑 Demo Access Credentials

The database contains seeded credentials to test different user roles. Log in with the following usernames and passwords:

| Role | Username | Password | Access / Capabilities |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `admin123` | Full workspace access, model registry management, global metrics. |
| **Teacher** | `teacher` | `teacher123` | Input grades/marks, register attendance, view academic predictors. |
| **Student** | `student1` | `student123` | View own prediction report, subject marks, and performance explanations. |
| **Parent** | `parent1` | `parent123` | View linked student's profile, predictions, and alerts. |
