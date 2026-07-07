from sqlalchemy import Column, Integer, String, Float, Date, DateTime, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.db.database import Base
import datetime

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False)  # admin, teacher, student, parent
    linked_student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"), nullable=True)

    student = relationship("Student", back_populates="user")

class Class(Base):
    __tablename__ = "classes"

    id = Column(Integer, primary_key=True, index=True)
    class_name = Column(String, nullable=False, unique=True)
    teacher_name = Column(String, nullable=False)

    students = relationship("Student", back_populates="classroom", cascade="all, delete-orphan")
    subjects = relationship("Subject", back_populates="classroom", cascade="all, delete-orphan")

class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    guardian_name = Column(String, nullable=False)
    guardian_email = Column(String, nullable=False)
    enrollment_date = Column(Date, default=datetime.date.today)

    classroom = relationship("Class", back_populates="students")
    user = relationship("User", back_populates="student", uselist=False)
    attendance = relationship("Attendance", back_populates="student", cascade="all, delete-orphan")
    marks = relationship("Marks", back_populates="student", cascade="all, delete-orphan")

class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    subject_name = Column(String, nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)

    classroom = relationship("Class", back_populates="subjects")
    attendance = relationship("Attendance", back_populates="subject", cascade="all, delete-orphan")
    marks = relationship("Marks", back_populates="subject", cascade="all, delete-orphan")

class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    date = Column(Date, nullable=False)
    status = Column(String, nullable=False)  # Present, Absent, Late

    student = relationship("Student", back_populates="attendance")
    subject = relationship("Subject", back_populates="attendance")

class Marks(Base):
    __tablename__ = "marks"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    exam_type = Column(String, nullable=False)  # Unit Test, Mid Term, Final Exam
    marks_obtained = Column(Float, nullable=False)
    max_marks = Column(Float, nullable=False, default=100.0)
    date = Column(Date, nullable=False)

    student = relationship("Student", back_populates="marks")
    subject = relationship("Subject", back_populates="marks")

class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id = Column(Integer, primary_key=True, index=True)
    model_type = Column(String, nullable=False)  # grade, pass_fail, topper, clustering
    algorithm = Column(String, nullable=False)
    trained_on = Column(DateTime, default=datetime.datetime.utcnow)
    metrics = Column(JSON, nullable=False)  # Dict of metrics
    is_active = Column(Boolean, default=False)
    file_path = Column(String, nullable=False)
