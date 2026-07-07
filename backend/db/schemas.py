from pydantic import BaseModel, EmailStr
from typing import Optional, List, Dict, Any
from datetime import date, datetime

# Token & Auth
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None

class UserBase(BaseModel):
    username: str
    role: str
    linked_student_id: Optional[int] = None

class UserCreate(BaseModel):
    username: str
    password: str
    role: str
    linked_student_id: Optional[int] = None

class UserOut(UserBase):
    id: int

    class Config:
        from_attributes = True

# Class
class ClassBase(BaseModel):
    class_name: str
    teacher_name: str

class ClassCreate(ClassBase):
    pass

class ClassOut(ClassBase):
    id: int

    class Config:
        from_attributes = True

# Subject
class SubjectBase(BaseModel):
    subject_name: str
    class_id: int

class SubjectCreate(SubjectBase):
    pass

class SubjectOut(SubjectBase):
    id: int

    class Config:
        from_attributes = True

# Student
class StudentBase(BaseModel):
    name: str
    class_id: int
    guardian_name: str
    guardian_email: str
    enrollment_date: Optional[date] = None

class StudentCreate(StudentBase):
    pass

class StudentUpdate(BaseModel):
    name: Optional[str] = None
    class_id: Optional[int] = None
    guardian_name: Optional[str] = None
    guardian_email: Optional[str] = None
    enrollment_date: Optional[date] = None

class StudentOut(StudentBase):
    id: int
    class_name: Optional[str] = None

    class Config:
        from_attributes = True

# Attendance
class AttendanceBase(BaseModel):
    student_id: int
    subject_id: int
    date: date
    status: str  # Present, Absent, Late

class AttendanceCreate(AttendanceBase):
    pass

class AttendanceOut(AttendanceBase):
    id: int
    student_name: Optional[str] = None
    subject_name: Optional[str] = None

    class Config:
        from_attributes = True

class AttendanceSummary(BaseModel):
    student_id: int
    student_name: str
    total_classes: int
    present_count: int
    absent_count: int
    late_count: int
    attendance_percentage: float

# Marks
class MarksBase(BaseModel):
    student_id: int
    subject_id: int
    exam_type: str  # Unit Test, Mid Term, Final Exam
    marks_obtained: float
    max_marks: float = 100.0
    date: date

class MarksCreate(MarksBase):
    pass

class MarksOut(MarksBase):
    id: int
    student_name: Optional[str] = None
    subject_name: Optional[str] = None

    class Config:
        from_attributes = True

class MarksSummary(BaseModel):
    student_id: int
    student_name: str
    subject_name: str
    exam_type: str
    marks_obtained: float
    max_marks: float
    percentage: float

# Predictions & Risk
class StudentPredictionOut(BaseModel):
    student_id: int
    student_name: str
    attendance_percentage: float
    predicted_grade: float
    pass_probability: float
    risk_score: float  # 0 to 100
    risk_level: str  # High, Medium, Low
    learning_cluster: str  # Consistent, Improving, At-Risk, Inconsistent
    recommendations: List[str]
    explanations: List[Dict[str, Any]]  # List of SHAP-like contributions

class ModelRegistryOut(BaseModel):
    id: int
    model_type: str
    algorithm: str
    trained_on: datetime
    metrics: Dict[str, Any]
    is_active: bool

    class Config:
        from_attributes = True
