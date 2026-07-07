import os
import pickle
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session
from backend.db.models import Student, Marks, Attendance, Subject, ModelRegistry

MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")

class PredictionService:
    def __init__(self):
        self.grade_model = None
        self.pass_fail_model = None
        self.clustering_bundle = None
        self.load_models()

    def load_models(self):
        try:
            grade_path = os.path.join(MODELS_DIR, "grade_model.pkl")
            if os.path.exists(grade_path):
                with open(grade_path, "rb") as f:
                    self.grade_model = pickle.load(f)
            
            pf_path = os.path.join(MODELS_DIR, "pass_fail_model.pkl")
            if os.path.exists(pf_path):
                with open(pf_path, "rb") as f:
                    self.pass_fail_model = pickle.load(f)

            cluster_path = os.path.join(MODELS_DIR, "clustering_bundle.pkl")
            # Try both names just in case
            if not os.path.exists(cluster_path):
                cluster_path = os.path.join(MODELS_DIR, "clustering_model.pkl")
                
            if os.path.exists(cluster_path):
                with open(cluster_path, "rb") as f:
                    self.clustering_bundle = pickle.load(f)
        except Exception as e:
            print(f"Error loading models: {e}")

    def get_student_features(self, db: Session, student_id: int):
        # 1. Fetch student
        student = db.query(Student).filter(Student.id == student_id).first()
        if not student:
            return None

        # 2. Get subject list
        subjects = db.query(Subject).filter(Subject.class_id == student.class_id).all()
        
        # 3. Calculate attendance
        att_records = db.query(Attendance).filter(Attendance.student_id == student_id).all()
        att_dict = {}
        status_weights = {"Present": 1.0, "Late": 0.5, "Absent": 0.0}
        
        for a in att_records:
            if a.subject_id not in att_dict:
                att_dict[a.subject_id] = []
            att_dict[a.subject_id].append(status_weights[a.status])
            
        subject_attendance = {}
        overall_att_scores = []
        for subj in subjects:
            weights = att_dict.get(subj.id, [])
            if weights:
                pct = (sum(weights) / len(weights)) * 100.0
                subject_attendance[subj.id] = pct
                overall_att_scores.extend(weights)
            else:
                subject_attendance[subj.id] = 80.0 # Default
                
        overall_attendance_pct = (sum(overall_att_scores) / len(overall_att_scores)) * 100.0 if overall_att_scores else 80.0

        # 4. Get Marks
        marks_records = db.query(Marks).filter(Marks.student_id == student_id).all()
        marks_dict = {}
        for m in marks_records:
            if m.subject_id not in marks_dict:
                marks_dict[m.subject_id] = {}
            pct = (m.marks_obtained / m.max_marks) * 100.0
            marks_dict[m.subject_id][m.exam_type] = pct

        subject_features = {}
        all_percentages = []
        
        for subj in subjects:
            m_data = marks_dict.get(subj.id, {})
            ut = m_data.get("Unit Test", 60.0)
            mt = m_data.get("Mid Term", 60.0)
            final = m_data.get("Final Exam", None)
            
            prev_avg = (ut + mt) / 2.0
            trend = mt - ut
            att_pct = subject_attendance[subj.id]
            interaction = (att_pct / 100.0) * prev_avg
            
            subject_features[subj.id] = {
                "subject_name": subj.subject_name,
                "attendance_percentage": att_pct,
                "Unit Test": ut,
                "Mid Term": mt,
                "Final Exam": final,
                "prev_avg_marks": prev_avg,
                "marks_trend": trend,
                "attendance_grade_interaction": interaction
            }
            
            # Save all scores for clustering later
            all_percentages.extend([ut, mt])
            if final is not None:
                all_percentages.append(final)

        # 5. Extract clustering inputs
        avg_marks = np.mean(all_percentages) if all_percentages else 60.0
        std_marks = np.std(all_percentages) if all_percentages else 0.0
        
        student_cluster_input = {
            "avg_marks": avg_marks,
            "marks_std": std_marks,
            "avg_attendance": overall_attendance_pct
        }

        return {
            "student_id": student.id,
            "student_name": student.name,
            "class_name": student.classroom.class_name,
            "overall_attendance": overall_attendance_pct,
            "subjects": subject_features,
            "cluster_input": student_cluster_input
        }

    def predict_student_performance(self, db: Session, student_id: int):
        # Reload models to make sure we use latest retrained models
        self.load_models()

        feats = self.get_student_features(db, student_id)
        if not feats:
            return None

        subject_predictions = {}
        overall_predicted_grade_sum = 0.0
        overall_pass_prob_sum = 0.0
        num_subjects = len(feats["subjects"])
        
        at_risk_subjects = []
        declining_subjects = []
        low_att_subjects = []

        feature_cols = ["attendance_percentage", "Unit Test", "Mid Term", "prev_avg_marks", "marks_trend", "attendance_grade_interaction"]

        for subj_id, f in feats["subjects"].items():
            # Create a dataframe for model inputs
            input_df = pd.DataFrame([[
                f["attendance_percentage"],
                f["Unit Test"],
                f["Mid Term"],
                f["prev_avg_marks"],
                f["marks_trend"],
                f["attendance_grade_interaction"]
            ]], columns=feature_cols)

            # Grade Prediction (Regression)
            if self.grade_model:
                pred_grade = self.grade_model.predict(input_df)[0]
            else:
                # Fallback heuristic
                pred_grade = f["prev_avg_marks"] + f["marks_trend"] * 0.2
                
            pred_grade = max(0.0, min(100.0, float(pred_grade)))
            overall_predicted_grade_sum += pred_grade

            # Pass/Fail Prediction (Classification)
            if self.pass_fail_model:
                if hasattr(self.pass_fail_model, "predict_proba"):
                    pass_prob = self.pass_fail_model.predict_proba(input_df)[0][1]
                else:
                    # Some models might not support predict_proba easily, fallback
                    decision = self.pass_fail_model.predict(input_df)[0]
                    pass_prob = 1.0 if decision == 1 else 0.0
            else:
                # Fallback heuristic
                pass_prob = 1.0 if pred_grade >= 40.0 else 0.0
                
            pass_prob = max(0.0, min(1.0, float(pass_prob)))
            overall_pass_prob_sum += pass_prob

            # Calculate individual subject risk score
            # Subj Risk = (1.0 - PassProb) * 60 + (100 - PredGrade) * 0.4
            subj_risk = (1.0 - pass_prob) * 60 + (100.0 - pred_grade) * 0.4
            # Add attendance penalty
            if f["attendance_percentage"] < 75.0:
                subj_risk += (75.0 - f["attendance_percentage"]) * 1.5
            subj_risk = max(0.0, min(100.0, float(subj_risk)))

            subject_predictions[subj_id] = {
                "subject_name": f["subject_name"],
                "attendance_percentage": f["attendance_percentage"],
                "unit_test_marks": f["Unit Test"],
                "mid_term_marks": f["Mid Term"],
                "final_exam_marks": f["Final Exam"],
                "predicted_grade": pred_grade,
                "pass_probability": pass_prob,
                "risk_score": subj_risk
            }

            # Collect signals for recommendations
            if subj_risk > 60:
                at_risk_subjects.append((f["subject_name"], pred_grade))
            if f["marks_trend"] < -5:
                declining_subjects.append((f["subject_name"], f["marks_trend"]))
            if f["attendance_percentage"] < 75:
                low_att_subjects.append((f["subject_name"], f["attendance_percentage"]))

        # Calculate overall averages
        avg_predicted_grade = overall_predicted_grade_sum / num_subjects if num_subjects > 0 else 60.0
        avg_pass_prob = overall_pass_prob_sum / num_subjects if num_subjects > 0 else 0.90
        
        # Unsupervised Clustering Profile
        cluster_name = "Consistent Achievers" # Default fallback
        if self.clustering_bundle:
            kmeans = self.clustering_bundle["kmeans"]
            scaler = self.clustering_bundle["scaler"]
            mapping = self.clustering_bundle["mapping"]
            
            c_in = feats["cluster_input"]
            c_df = pd.DataFrame([[c_in["avg_marks"], c_in["marks_std"], c_in["avg_attendance"]]], 
                                columns=["avg_marks", "marks_std", "avg_attendance"])
            
            c_scaled = scaler.transform(c_df)
            c_idx = kmeans.predict(c_scaled)[0]
            cluster_name = mapping.get(str(c_idx), mapping.get(c_idx, "Consistent Achievers"))
        else:
            # Fallback clustering logic based on simple rules
            avg_m = feats["cluster_input"]["avg_marks"]
            avg_a = feats["cluster_input"]["avg_attendance"]
            if avg_m < 50 or avg_a < 70:
                cluster_name = "Underachieving / At-Risk"
            elif avg_m >= 78 and avg_a >= 90:
                cluster_name = "Consistent Achievers"
            elif avg_m >= 60 and avg_a >= 80:
                cluster_name = "Effort-Driven / Improving"
            else:
                cluster_name = "Inconsistent"

        # Calculate Composite Early Warning Risk Score (0 - 100)
        # We weigh: overall attendance, overall pass probability, cluster profile, and any failing marks trends
        att_factor = max(0.0, 100.0 - feats["overall_attendance"]) # low attendance increases risk
        pass_factor = (1.0 - avg_pass_prob) * 100.0
        grade_factor = max(0.0, 100.0 - avg_predicted_grade)
        
        # Base composite risk
        risk_score = (att_factor * 0.35) + (pass_factor * 0.40) + (grade_factor * 0.25)
        
        # Boost risk if designated in At-Risk cluster
        if cluster_name == "Underachieving / At-Risk":
            risk_score += 15
        elif cluster_name == "Inconsistent":
            risk_score += 8
            
        risk_score = max(0.0, min(100.0, float(risk_score)))
        
        if risk_score > 65:
            risk_level = "High"
        elif risk_score > 35:
            risk_level = "Medium"
        else:
            risk_level = "Low"

        # Generate Actionable recommendations
        recs = []
        if low_att_subjects:
            subj_list = ", ".join([f"{name} ({pct:.1f}%)" for name, pct in low_att_subjects])
            recs.append(f"CRITICAL: Raise attendance in: {subj_list}. Low attendance is severely impacting performance.")
        
        if at_risk_subjects:
            subj_list = ", ".join([f"{name} (Predicted: {grade:.1f}%)" for name, grade in at_risk_subjects])
            recs.append(f"ACADEMIC ALERT: Focus heavily on {subj_list}. Practice unit exercises to pass the final exam.")
            
        if declining_subjects:
            subj_list = ", ".join([f"{name} (dropped {abs(trend):.1f} pts)" for name, trend in declining_subjects])
            recs.append(f"WARNING: Grade drop observed in: {subj_list}. Set up a revision plan to reverse this trend.")

        # Behavioral recommendations based on clusters
        if cluster_name == "Underachieving / At-Risk":
            recs.append("INTERVENTION REQUIRED: Schedule a parent-teacher meeting. Consider setting up a personalized study schedule.")
        elif cluster_name == "Inconsistent":
            recs.append("BEHAVIOR FOCUS: Study habits are unstable. Focus on daily learning routines and complete mock tests for stability.")
        elif cluster_name == "Effort-Driven / Improving":
            recs.append("ENCOURAGEMENT: Showing steady effort. Focus on clarifying complex math/science questions to enter the top-tier.")
        elif cluster_name == "Consistent Achievers":
            recs.append("EXCELLENT PERFORMANCE: Maintain current consistency. You have potential to top the class. Try advanced exercises.")

        if not recs:
            recs.append("All academic parameters look healthy. Keep up the excellent work!")

        # Create SHAP-like explanations for the grade prediction
        # We explain how features pull the score up or down relative to a base value (e.g. class average of 65.0)
        explanations = []
        for subj_id, f in feats["subjects"].items():
            base_value = 65.0
            pred = subject_predictions[subj_id]["predicted_grade"]
            
            # Simple contribution calculator (SHAP simulator)
            # Attendance contribution:
            att_diff = f["attendance_percentage"] - 80.0 # base reference
            att_impact = att_diff * 0.25 # weight
            
            # Previous grades contribution:
            grade_diff = f["prev_avg_marks"] - 65.0
            grade_impact = grade_diff * 0.55
            
            # Trend contribution:
            trend_impact = f["marks_trend"] * 0.40
            
            # Normalise contributions so they sum up to pred - base_value
            raw_sum = att_impact + grade_impact + trend_impact
            actual_diff = pred - base_value
            
            if abs(raw_sum) > 0.001:
                scale = actual_diff / raw_sum
                att_contrib = att_impact * scale
                grade_contrib = grade_impact * scale
                trend_contrib = trend_impact * scale
            else:
                att_contrib = actual_diff * 0.3
                grade_contrib = actual_diff * 0.5
                trend_contrib = actual_diff * 0.2
                
            explanations.append({
                "subject_id": subj_id,
                "subject_name": f["subject_name"],
                "base_value": base_value,
                "predicted_grade": pred,
                "contributions": [
                    {"feature": "Attendance Rate", "value": f["attendance_percentage"], "impact": float(att_contrib)},
                    {"feature": "Prior Marks Level", "value": f["prev_avg_marks"], "impact": float(grade_contrib)},
                    {"feature": "Academic Trend", "value": f["marks_trend"], "impact": float(trend_contrib)}
                ]
            })

        return {
            "student_id": feats["student_id"],
            "student_name": feats["student_name"],
            "class_name": feats["class_name"],
            "attendance_percentage": feats["overall_attendance"],
            "predicted_grade": avg_predicted_grade,
            "pass_probability": avg_pass_prob,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "learning_cluster": cluster_name,
            "recommendations": recs,
            "subject_details": list(subject_predictions.values()),
            "explanations": explanations
        }

    def get_toppers_list(self, db: Session, class_id: int, top_n: int = 5):
        # Fetch students of class
        students = db.query(Student).filter(Student.class_id == class_id).all()
        if not students:
            return []

        toppers = []
        for s in students:
            pred_res = self.predict_student_performance(db, s.id)
            if pred_res:
                # Topper metric: High predicted grade and low volatility (Consistent Achievers preferred)
                # Topper Score = Grade * 0.85 + (100 - risk_score) * 0.15
                topper_score = pred_res["predicted_grade"] * 0.85 + (100.0 - pred_res["risk_score"]) * 0.15
                toppers.append({
                    "student_id": s.id,
                    "student_name": s.name,
                    "predicted_grade": pred_res["predicted_grade"],
                    "risk_score": pred_res["risk_score"],
                    "learning_cluster": pred_res["learning_cluster"],
                    "topper_score": topper_score
                })

        # Sort and limit
        toppers = sorted(toppers, key=lambda x: x["topper_score"], reverse=True)
        return toppers[:top_n]

prediction_service = PredictionService()
