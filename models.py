from datetime import datetime
from enum import Enum
from typing import List, Optional
from sqlalchemy import String, Integer, Text, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Базовий клас для всіх моделей
class Base(DeclarativeBase):
    pass

# --- ENUMS (Переліки для уникнення помилок у статусах) ---

class UserRole(str, Enum):
    STUDENT = "student"                      # Студент
    TEACHER = "teacher"                      # Науковий керівник / Викладач
    HEAD_OF_DEPARTMENT = "head_of_department" # Завідувач кафедри (нова роль)
    DEC_MEMBER = "dec_member"                # Член комісії ДЕК (нова роль)
    ADMIN = "admin"                          # Адміністратор системи / Суперадмін

class EducationLevel(str, Enum):
    BACHELOR = "bachelor"                    # Бакалавр
    MASTER = "master"                        # Магістр

class TopicStatus(str, Enum):
    FREE = "FREE"                            # Тема вільна
    RESERVED = "RESERVED"                    # Місце заморожено під власну тему студента
    IN_PROGRESS = "IN_PROGRESS"              # Тема затверджена, проєкт виконується
    PENDING = "PENDING"                      # Очікує розгляду викладачем
    PENDING_CUSTOM = "PENDING_CUSTOM"        # Власна тема студента на розгляді (72 год)

class ApplicationStatus(str, Enum):
    PENDING = "PENDING"                      # На розгляді
    APPROVED = "APPROVED"                    # Схвалено
    REJECTED = "REJECTED"                    # Відхилено
    EXPIRED = "EXPIRED"                      # Прострочено (таймаут 72 години)

class ProjectStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"              # В процесі виконання
    READY_FOR_DEFENSE = "READY_FOR_DEFENSE"  # Пройдено погодження, допущено до захисту
    DEFENDED = "DEFENDED"                    # Захист завершено, оцінку виставлено


# --- СУТНОСТІ ОРГАНІЗАЦІЙНОЇ СТРУКТУРИ ---

class Faculty(Base):
    __tablename__ = "faculties"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False) #
    
    # Зв'язки
    academic_groups: Mapped[List["AcademicGroup"]] = relationship(back_populates="faculty")
    departments: Mapped[List["Department"]] = relationship(back_populates="faculty")


class AcademicGroup(Base):
    __tablename__ = "academic_groups"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    faculty_id: Mapped[int] = mapped_column(ForeignKey("faculties.id")) #
    name: Mapped[str] = mapped_column(String(50), nullable=False) #
    education_level: Mapped[EducationLevel] = mapped_column(SQLEnum(EducationLevel), nullable=False) # Бакалавр/Магістр
    
    # Зв'язки
    faculty: Mapped["Faculty"] = relationship(back_populates="academic_groups")
    students: Mapped[List["Student"]] = relationship(back_populates="group")


class Department(Base):
    __tablename__ = "departments"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    faculty_id: Mapped[int] = mapped_column(ForeignKey("faculties.id")) #
    name: Mapped[str] = mapped_column(String(255), nullable=False) #
    
    # Зв'язки
    faculty: Mapped["Faculty"] = relationship(back_populates="departments")
    teachers: Mapped[List["Teacher"]] = relationship(back_populates="department")


# --- СУТНОСТІ КОРИСТУВАЧІВ ---

class User(Base):
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False) #
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False) #
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False) #
    role: Mapped[UserRole] = mapped_column(SQLEnum(UserRole), nullable=False) # Наша розширена модель з 5 ролей
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow) #
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow) #
    
    # Зв'язки один-до-одного для профілів
    student_profile: Mapped[Optional["Student"]] = relationship(back_populates="user")
    teacher_profile: Mapped[Optional["Teacher"]] = relationship(back_populates="user")


class Student(Base):
    __tablename__ = "students"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True) #
    group_id: Mapped[int] = mapped_column(ForeignKey("academic_groups.id")) #
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow) #
    
    # Зв'язки
    user: Mapped["User"] = relationship(back_populates="student_profile")
    group: Mapped["AcademicGroup"] = relationship(back_populates="students")
    applications: Mapped[List["Application"]] = relationship(back_populates="student")
    project: Mapped[Optional["Project"]] = relationship(back_populates="student")


class Teacher(Base):
    __tablename__ = "teachers"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True) #
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id")) #
    max_students: Mapped[int] = mapped_column(Integer, default=5) # Максимальний загальний ліміт квоти
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow) #
    
    # Зв'язки
    user: Mapped["User"] = relationship(back_populates="teacher_profile")
    department: Mapped["Department"] = relationship(back_populates="teachers")
    topics: Mapped[List["Topic"]] = relationship(back_populates="teacher")


# --- ПРОЦЕС MATCHMAKING ТА ПРОЄКТИ ---

class Topic(Base):
    __tablename__ = "topics"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(505), nullable=False) #
    description: Mapped[Optional[str]] = mapped_column(Text) #
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id")) #
    max_slots: Mapped[int] = mapped_column(Integer, default=1) #
    current_slots: Mapped[int] = mapped_column(Integer, default=0) #
    status: Mapped[TopicStatus] = mapped_column(SQLEnum(TopicStatus), default=TopicStatus.FREE) #
    
    # Інтелектуальне доопрацювання: Жорстке розділення тем на рівні
    education_level: Mapped[EducationLevel] = mapped_column(SQLEnum(EducationLevel), nullable=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow) #
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow) #
    
    # Зв'язки
    teacher: Mapped["Teacher"] = relationship(back_populates="topics")
    applications: Mapped[List["Application"]] = relationship(back_populates="topic")
    projects: Mapped[List["Project"]] = relationship(back_populates="topic")


class Application(Base):
    __tablename__ = "applications"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id")) #
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id")) #
    status: Mapped[ApplicationStatus] = mapped_column(SQLEnum(ApplicationStatus), default=ApplicationStatus.PENDING) #
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow) #
    expires_at: Mapped[datetime] = mapped_column(DateTime) # Час закінчення 72 годин заморозки
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow) #
    
    # Зв'язки
    student: Mapped["Student"] = relationship(back_populates="applications")
    topic: Mapped["Topic"] = relationship(back_populates="applications")


class Project(Base):
    __tablename__ = "projects"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), unique=True) # Один студент - один активний проєкт
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id")) #
    status: Mapped[ProjectStatus] = mapped_column(SQLEnum(ProjectStatus), default=ProjectStatus.IN_PROGRESS) #
    
    defense_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True) # Назначається адміном перед ДЕК
    final_grade: Mapped[Optional[int]] = mapped_column(Integer, nullable=True) # Розраховується автоматично
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow) #
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow) #
    
    # Зв'язки
    student: Mapped["Student"] = relationship(back_populates="project")
    topic: Mapped["Topic"] = relationship(back_populates="projects")
    files: Mapped[List["ProjectFile"]] = relationship(back_populates="project")
    reviews: Mapped[List["ProjectReview"]] = relationship(back_populates="project")
    dec_ratings: Mapped[List["DECRating"]] = relationship(back_populates="project")


# --- АРТЕФАКТИ, ЖУРНАЛИ ТА ОЦІНЮВАННЯ ДЕК ---

class ProjectFile(Base):
    __tablename__ = "project_files"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id")) #
    file_url: Mapped[str] = mapped_column(String(505), nullable=False) # Шлях до хмари (PDF/A)
    version: Mapped[int] = mapped_column(Integer, default=1) # Для ведення історії версій роботи
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow) #
    
    # Зв'язки
    project: Mapped["Project"] = relationship(back_populates="files")


class ProjectReview(Base):
    __tablename__ = "project_reviews"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id")) #
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id")) # Керівник, Зав. Кафедри або Відділ
    comment: Mapped[str] = mapped_column(Text, nullable=False) # Текст візи/зауваження
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow) #
    
    # Зв'язки
    project: Mapped["Project"] = relationship(back_populates="reviews")


class DECRating(Base):
    """
    Інтелектуальне доопрацювання: Таблиця для "живого" виставлення балів комісією ДЕК.
    Кожен член комісії незалежно вводить свої бали за критеріями з шаблону demo11.
    """
    __tablename__ = "dec_ratings"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id")) # Хто саме з комісії оцінює
    
    score_presentation: Mapped[int] = mapped_column(Integer, default=0) # Критерій 1: Доповідь (max 20)
    score_answers: Mapped[int] = mapped_column(Integer, default=0)      # Критерій 2: Відповіді (max 30)
    score_practical: Mapped[int] = mapped_column(Integer, default=0)    # Критерій 3: Практична цінність (max 50)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Зв'язки
    project: Mapped["Project"] = relationship(back_populates="dec_ratings")
    user: Mapped["User"] = relationship()