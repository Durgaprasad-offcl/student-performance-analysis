import datetime
import random
import hashlib
import os
from sqlalchemy.orm import Session
from backend.db.database import engine, Base, SessionLocal
from backend.db.models import User, Class, Student, Subject, Attendance, Marks

# Secure password hashing without external compiled dependencies
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    db_val = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100000)
    return f"{salt.hex()}:{db_val.hex()}"

def seed_db(db: Session):
    # Ensure tables are created
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    print("Database tables initialized.")

    # 1. Create Default Users
    admin_user = User(
        username="admin",
        password_hash=hash_password("admin123"),
        role="admin"
    )
    teacher_user = User(
        username="teacher",
        password_hash=hash_password("teacher123"),
        role="teacher"
    )
    db.add(admin_user)
    db.add(teacher_user)
    
    # 2. Create Classes
    class_names = ["Grade 10-A", "Grade 11-A", "Grade 12-A"]
    teachers = ["Sarah Connor", "Walter White", "Charles Xavier"]
    classes = []
    for c_name, t_name in zip(class_names, teachers):
        cls = Class(class_name=c_name, teacher_name=t_name)
        db.add(cls)
        classes.append(cls)
    db.commit()
    
    # Refresh to load IDs
    for cls in classes:
        db.refresh(cls)

    # 3. Create Subjects
    subjects_data = ["Mathematics", "Science", "English", "History"]
    subjects = []
    for cls in classes:
        for subj_name in subjects_data:
            subj = Subject(subject_name=subj_name, class_id=cls.id)
            db.add(subj)
            subjects.append(subj)
    db.commit()
    
    # Refresh to load IDs
    for subj in subjects:
        db.refresh(subj)

    # 4. Create Students (200+)
    first_names = ["James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda", "William", "Elizabeth", 
                   "David", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen", 
                   "Christopher", "Nancy", "Daniel", "Lisa", "Matthew", "Betty", "Anthony", "Margaret", "Mark", "Sandra"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Miller", "Davis", "Garcia", "Rodriguez", "Wilson", 
                  "Martinez", "Anderson", "Taylor", "Thomas", "Hernandez", "Moore", "Martin", "Jackson", "Thompson", "White"]

    students = []
    num_students = 210
    enrollment_start = datetime.date(2025, 9, 1)

    print(f"Generating {num_students} students...")
    for i in range(num_students):
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        cls = random.choice(classes)
        g_first = random.choice(first_names)
        g_last = random.choice(last_names)
        g_name = f"{g_first} {g_last}"
        g_email = f"{g_first.lower()}.{g_last.lower()}{random.randint(10,99)}@example.com"
        
        student = Student(
            name=name,
            class_id=cls.id,
            guardian_name=g_name,
            guardian_email=g_email,
            enrollment_date=enrollment_start + datetime.timedelta(days=random.randint(0, 30))
        )
        db.add(student)
        students.append(student)
    db.commit()

    for s in students:
        db.refresh(s)

    # 5. Create linked student and parent accounts for the first 10 students for demo purposes
    for i in range(10):
        s = students[i]
        username_s = f"student{s.id}"
        username_p = f"parent{s.id}"
        
        s_user = User(
            username=username_s,
            password_hash=hash_password("student123"),
            role="student",
            linked_student_id=s.id
        )
        p_user = User(
            username=username_p,
            password_hash=hash_password("parent123"),
            role="parent",
            linked_student_id=s.id
        )
        db.add(s_user)
        db.add(p_user)
    db.commit()

    # 6. Generate Attendance & Marks
    # Let's run a loop for the past 60 days
    today = datetime.date.today()
    start_date = today - datetime.timedelta(days=60)
    date_list = [start_date + datetime.timedelta(days=x) for x in range(60)]
    # Filter out weekends
    school_days = [d for d in date_list if d.weekday() < 5]

    print("Generating attendance and marks data...")
    
    # We assign each student a "profile group" to make the correlation realistic
    # Profile 1: High Attendance (90-100%), High Marks (80-100) -> 60% of students
    # Profile 2: Medium Attendance (75-90%), Average Marks (65-80) -> 25% of students
    # Profile 3: Poor Attendance (50-75%), Low Marks (30-65) -> 12% of students
    # Profile 4: Inconsistent (80-95% attendance, but highly volatile marks) -> 3% of students
    student_profiles = {}
    for s in students:
        rand_val = random.random()
        if rand_val < 0.60:
            student_profiles[s.id] = "high"
        elif rand_val < 0.85:
            student_profiles[s.id] = "medium"
        elif rand_val < 0.97:
            student_profiles[s.id] = "poor"
        else:
            student_profiles[s.id] = "inconsistent"

    # Generate subjects mapped by class_id
    class_subjects = {}
    for subj in subjects:
        if subj.class_id not in class_subjects:
            class_subjects[subj.class_id] = []
        class_subjects[subj.class_id].append(subj)

    # Insert attendance records
    attendance_records = []
    for d in school_days:
        for s in students:
            profile = student_profiles[s.id]
            # Probability of being present
            if profile == "high":
                pres_prob = 0.95
            elif profile == "medium":
                pres_prob = 0.82
            elif profile == "poor":
                pres_prob = 0.60
            else:  # inconsistent
                pres_prob = 0.90
            
            # Select subjects for this student's class
            subjs = class_subjects.get(s.class_id, [])
            for subj in subjs:
                # To prevent database size bloat, we record attendance 
                # for 1 random subject per student per school day
                pass
            
            # Instead of recording every subject every day (which would be 210 * 4 * 43 days = 36,000+ rows),
            # we will record attendance for 2 random subjects per day for each student (about 18,000 rows).
            sampled_subjects = random.sample(subjs, k=2) if len(subjs) >= 2 else subjs
            for subj in sampled_subjects:
                rand_val = random.random()
                if rand_val < pres_prob:
                    status = "Present"
                elif rand_val < pres_prob + (1 - pres_prob) * 0.4:
                    status = "Late"
                else:
                    status = "Absent"
                
                att = Attendance(
                    student_id=s.id,
                    subject_id=subj.id,
                    date=d,
                    status=status
                )
                db.add(att)
    
    db.commit()
    print("Attendance data generated.")

    # Generate Marks (Unit Test, Mid Term, Final Exam)
    # Unit Test: ~40 days ago
    # Mid Term: ~20 days ago
    # Final Exam: ~3 days ago
    exam_dates = {
        "Unit Test": today - datetime.timedelta(days=40),
        "Mid Term": today - datetime.timedelta(days=20),
        "Final Exam": today - datetime.timedelta(days=3)
    }

    for s in students:
        profile = student_profiles[s.id]
        subjs = class_subjects.get(s.class_id, [])
        
        # Base mark multiplier based on profile
        if profile == "high":
            base_min, base_max = 78, 98
        elif profile == "medium":
            base_min, base_max = 60, 82
        elif profile == "poor":
            base_min, base_max = 30, 62
        else:  # inconsistent
            base_min, base_max = 45, 88

        for subj in subjs:
            # Subject specific performance bias
            subj_bias = random.randint(-5, 5)
            
            # Create exam entries
            for exam_type, exam_date in exam_dates.items():
                # Let's add standard trend improvements
                # High/medium profile generally improves slightly, poor profile stays low or drops
                trend_boost = 0
                if exam_type == "Mid Term":
                    trend_boost = random.randint(-2, 4)
                elif exam_type == "Final Exam":
                    trend_boost = random.randint(-1, 6)
                
                # Inconsistent profile has large random shocks
                if profile == "inconsistent":
                    mark_obtained = random.randint(30, 95)
                else:
                    mark_obtained = random.randint(base_min, base_max) + subj_bias + trend_boost
                
                # Constrain to 0 - 100
                mark_obtained = max(0.0, min(100.0, float(mark_obtained)))

                # Add marks entry
                marks_entry = Marks(
                    student_id=s.id,
                    subject_id=subj.id,
                    exam_type=exam_type,
                    marks_obtained=mark_obtained,
                    max_marks=100.0,
                    date=exam_date
                )
                db.add(marks_entry)
                
    db.commit()
    print("Academic marks data generated successfully.")
    print("Seeding completed successfully!")

if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed_db(db)
    finally:
        db.close()
