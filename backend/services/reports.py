import io
import csv
import base64
import datetime
from sqlalchemy.orm import Session
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

from backend.db.models import Student, Class, Marks, Attendance, Subject
from backend.ml.predict import prediction_service
from backend.ml.explain import generate_explanation_chart

def generate_student_pdf(db: Session, student_id: int) -> bytes:
    """
    Generates a highly-stylized PDF academic profile report with AI predictions,
    explanations, and recommendations for a student.
    """
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise ValueError("Student not found")

    # Get predictions
    pred = prediction_service.predict_student_performance(db, student_id)
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40, leftMargin=40,
        topMargin=40, bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=colors.HexColor('#1e3a8a'),
        alignment=0, # Left
        spaceAfter=15
    )
    
    h1_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor('#0f172a'),
        spaceBefore=10,
        spaceAfter=10
    )
    
    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#334155')
    )

    bold_body_style = ParagraphStyle(
        'BodyTextBold',
        parent=body_style,
        fontName='Helvetica-Bold'
    )
    
    table_text = ParagraphStyle(
        'TableText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#334155')
    )

    table_header = ParagraphStyle(
        'TableHeader',
        parent=table_text,
        fontName='Helvetica-Bold',
        textColor=colors.white
    )

    rec_style = ParagraphStyle(
        'Recommendation',
        parent=body_style,
        leftIndent=15,
        firstLineIndent=-10,
        spaceAfter=6
    )

    story = []

    # 1. Header Band
    story.append(Paragraph("AI STUDENT PERFORMANCE REPORT", title_style))
    story.append(Spacer(1, 5))
    
    # Metadata grid
    meta_data = [
        [Paragraph(f"<b>Student Name:</b> {student.name}", body_style), Paragraph(f"<b>Class:</b> {student.classroom.class_name}", body_style)],
        [Paragraph(f"<b>Guardian:</b> {student.guardian_name}", body_style), Paragraph(f"<b>Guardian Email:</b> {student.guardian_email}", body_style)],
        [Paragraph(f"<b>Report Date:</b> {datetime.date.today().strftime('%B %d, %Y')}", body_style), Paragraph(f"<b>Enrollment Date:</b> {student.enrollment_date.strftime('%B %d, %Y') if student.enrollment_date else 'N/A'}", body_style)]
    ]
    meta_table = Table(meta_data, colWidths=[3.25*inch, 3.25*inch])
    meta_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 15))
    
    # 2. Executive Summary Box (KPIs)
    kpis = [
        [
            Paragraph("<b>Overall Attendance</b>", body_style),
            Paragraph("<b>Predicted Final Grade</b>", body_style),
            Paragraph("<b>Early Warning Risk</b>", body_style),
            Paragraph("<b>Learning Profile</b>", body_style)
        ],
        [
            Paragraph(f"<font size=16 color='#1e3a8a'><b>{pred['attendance_percentage']:.1f}%</b></font>", body_style),
            Paragraph(f"<font size=16 color='#1e3a8a'><b>{pred['predicted_grade']:.1f}%</b></font>", body_style),
            Paragraph(f"<font size=16 color='{ '#f43f5e' if pred['risk_level'] == 'High' else '#d97706' if pred['risk_level'] == 'Medium' else '#10b981' }'><b>{pred['risk_score']:.1f}% ({pred['risk_level']})</b></font>", body_style),
            Paragraph(f"<font size=12 color='#0f172a'><b>{pred['learning_cluster']}</b></font>", body_style)
        ]
    ]
    kpi_table = Table(kpis, colWidths=[1.7*inch, 1.7*inch, 1.7*inch, 1.9*inch])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f8fafc')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#e2e8f0')),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 15))

    # 3. Academic Details Table
    story.append(Paragraph("Subject-Wise Performance & Predictions", h1_style))
    
    headers = [
        Paragraph("Subject", table_header),
        Paragraph("Attendance", table_header),
        Paragraph("Unit Test", table_header),
        Paragraph("Mid Term", table_header),
        Paragraph("Final (Pred)", table_header),
        Paragraph("Pass Prob", table_header),
        Paragraph("Risk Score", table_header)
    ]
    
    perf_data = [headers]
    for s_details in pred["subject_details"]:
        row = [
            Paragraph(s_details["subject_name"], table_text),
            Paragraph(f"{s_details['attendance_percentage']:.1f}%", table_text),
            Paragraph(f"{s_details['unit_test_marks']:.1f}%", table_text),
            Paragraph(f"{s_details['mid_term_marks']:.1f}%", table_text),
            Paragraph(f"<b>{s_details['predicted_grade']:.1f}%</b>", table_text),
            Paragraph(f"{s_details['pass_probability']*100:.0f}%", table_text),
            Paragraph(f"<font color='{'#f43f5e' if s_details['risk_score'] > 60 else '#d97706' if s_details['risk_score'] > 35 else '#10b981'}'><b>{s_details['risk_score']:.1f}</b></font>", table_text)
        ]
        perf_data.append(row)
        
    perf_table = Table(perf_data, colWidths=[1.6*inch, 0.9*inch, 0.8*inch, 0.8*inch, 1.0*inch, 0.9*inch, 1.0*inch])
    perf_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e3a8a')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#cbd5e1')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')]),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
    ]))
    story.append(perf_table)
    story.append(Spacer(1, 15))

    # 4. SHAP/Explainability Analysis Plot (from base64)
    # We will grab the first subject's explanation to include in the PDF as a highlight
    story.append(Paragraph("AI Prediction Explanation (SHAP Value Highlights)", h1_style))
    if pred["explanations"]:
        highlight_expl = pred["explanations"][0]
        # Generate chart image
        img_url = generate_explanation_chart(highlight_expl["contributions"], highlight_expl["subject_name"])
        # Split out headers and convert base64 to bytes
        img_data = base64.b64decode(img_url.split(",")[1])
        img_buffer = io.BytesIO(img_data)
        
        # Add explanation chart flowable
        chart_flow = Image(img_buffer, width=5.5*inch, height=2.53*inch)
        explanation_box = [
            Paragraph(f"The chart below explains the key contributing factors in the prediction of student's final grade in <b>{highlight_expl['subject_name']}</b>. Positive impacts push the score above the class baseline average (65%), while negative impacts pull it down.", body_style),
            Spacer(1, 5),
            chart_flow
        ]
        story.append(KeepTogether(explanation_box))
        
    story.append(Spacer(1, 15))

    # 5. Actionable Recommendations Block
    rec_box = [
        Paragraph("Actionable Recommendations & Interventions", h1_style),
        Spacer(1, 5),
    ]
    for r in pred["recommendations"]:
        rec_box.append(Paragraph(f"• {r}", rec_style))
        
    story.append(KeepTogether(rec_box))

    # Build PDF
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def generate_class_csv(db: Session, class_id: int) -> bytes:
    """
    Generates a CSV report summarizing the attendance, grades, predicted final score,
    and risk levels of all students in a classroom.
    """
    classroom = db.query(Class).filter(Class.id == class_id).first()
    if not classroom:
        raise ValueError("Class not found")

    output = io.StringIO()
    writer = csv.writer(output)

    # Headers
    writer.writerow([
        "Student ID", "Student Name", "Class Name", "Overall Attendance %", 
        "Predicted Final Grade %", "Pass Probability %", "Early Warning Risk Score", "Risk Level", "Learning Profile"
    ])

    for s in classroom.students:
        pred = prediction_service.predict_student_performance(db, s.id)
        if pred:
            writer.writerow([
                s.id, s.name, classroom.class_name, f"{pred['attendance_percentage']:.2f}",
                f"{pred['predicted_grade']:.2f}", f"{pred['pass_probability']*100:.2f}",
                f"{pred['risk_score']:.2f}", pred["risk_level"], pred["learning_cluster"]
            ])
        else:
            # Fallback if no prediction could be generated
            writer.writerow([
                s.id, s.name, classroom.class_name, "N/A", "N/A", "N/A", "N/A", "N/A", "N/A"
            ])

    return output.getvalue().encode('utf-8')
