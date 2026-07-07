import os
import datetime

LOGS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "logs"))
os.makedirs(LOGS_DIR, exist_ok=True)
NOTIF_LOG_PATH = os.path.join(LOGS_DIR, "notifications.log")

def send_early_warning_alert(student_name: str, class_name: str, guardian_name: str, guardian_email: str, risk_score: float, risk_level: str, recommendations: list):
    """
    Simulates sending an SMTP email alert to parents/guardians and teachers when
    a student's risk score exceeds the alert threshold. Logs transmission details.
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    subject = f"ACADEMIC INTERVENTION ALERT: Academic Support Required for {student_name}"
    
    body = f"""
================================================================================
EMAIL NOTIFICATION - SENT ON {timestamp}
Sender: academic-alerts@institution.edu
Recipient: {guardian_email} (Guardian: {guardian_name})
CC: class-teacher@{class_name.lower().replace(' ', '')}.edu
Subject: {subject}

Dear {guardian_name},

This is an automated notification from the Student Academic Support Team. 

Our AI-driven Student Performance System has flagged that {student_name} ({class_name}) is currently at {risk_level} Risk of academic distress.

Current Evaluation Summary:
- Composite Risk Score: {risk_score:.1f} / 100
- Risk Category: {risk_level}

Suggested Support Actions:
"""
    for rec in recommendations:
        body += f"  * {rec}\n"
        
    body += """
Please review these recommendations and connect with the class advisor to schedule an academic counseling session. Early interventions are proven to restore grade trajectories.

Sincerely,
Student Support Services Office
================================================================================
"""

    # Print to console for server logs
    print(f"[NOTIFICATION] Dispatched alert for {student_name} to {guardian_email} (Risk Score: {risk_score:.1f})")

    # Append to local notifications log file
    with open(NOTIF_LOG_PATH, "a") as log_file:
        log_file.write(body + "\n")
        
    return {
        "status": "success",
        "dispatched_at": timestamp,
        "recipient": guardian_email,
        "subject": subject
    }
