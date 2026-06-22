from fastapi import FastAPI
from database import engine, SessionLocal
from routers import auth, student, teacher, head, admin
from fastapi.responses import FileResponse
import models

app = FastAPI(
    title="ІС-СНП API",
    description="Інтелектуальна система супроводу життєвого циклу наукових проєктів",
    version="1.0.0"
)

# Автоматично створюємо таблиці в базі даних
models.Base.metadata.create_all(bind=engine)

# Підключаємо бекенд-роутери
app.include_router(auth.router)
app.include_router(student.router)
app.include_router(teacher.router)
app.include_router(head.router)
app.include_router(admin.router)


@app.on_event("startup")
def seed_data():
    db = SessionLocal()
    try:
        if db.query(models.User).count() == 0:
            print("🚀 База порожня! Починаємо генерацію тестових користувачів...")
            
            faculty = models.Faculty(name="Факультет комп'ютерних наук та фізико-математичних наук")
            db.add(faculty)
            db.flush()
            
            department = models.Department(faculty_id=faculty.id, name="Кафедра Програмного забезпечення")
            db.add(department)
            db.flush()
            
            group = models.AcademicGroup(faculty_id=faculty.id, name="241-М", education_level=models.EducationLevel.MASTER)
            db.add(group)
            db.flush()

            user_student = models.User(full_name="Alex Smith", email="student@ksu.edu", password_hash="student123", role=models.UserRole.STUDENT)
            db.add(user_student)
            db.flush()
            student_profile = models.Student(user_id=user_student.id, group_id=group.id)
            db.add(student_profile)

            user_teacher = models.User(full_name="Dr. Eleanor Richards", email="teacher@ksu.edu", password_hash="teacher123", role=models.UserRole.TEACHER)
            db.add(user_teacher)
            db.flush()
            teacher_profile = models.Teacher(user_id=user_teacher.id, department_id=department.id, max_students=6)
            db.add(teacher_profile)
            db.flush()

            user_head = models.User(
                full_name="Robert Jenkins", 
                email="head@ksu.edu", 
                password_hash="head123", 
                role=models.UserRole.HEAD_OF_DEPARTMENT
            )
            db.add(user_head)
            db.flush()

            user_admin = models.User(
                full_name="Системний Адміністратор", 
                email="admin@ksu.edu", 
                password_hash="admin123", 
                role=models.UserRole.ADMIN
            )
            db.add(user_admin)
            
            test_topic = models.Topic(
                title="Розробка інтелектуальних систем на базі архітектури FastAPI",
                description="Дослідження現代них підходів до проектування високопродуктивних бекенд-систем.",
                education_level=models.EducationLevel.MASTER,
                teacher_id=teacher_profile.id,
                status=models.TopicStatus.FREE
            )
            db.add(test_topic)

            db.commit()
            print("✅ Тестові користувачі успішно створені:")
            print("   👉 Студент: student@ksu.edu | Пароль: student123")
            print("   👉 Викладач: teacher@ksu.edu | Пароль: teacher123")
            print("   👉 Зав. Кафедри: head@ksu.edu | Пароль: head123")
            print("   👉 Тех. Адмін: admin@ksu.edu | Пароль: admin123")
    finally:
        db.close()


@app.get("/")
@app.get("/login", response_class=FileResponse)
def get_login_page():
    return FileResponse("templates/login.html")

@app.get("/student", response_class=FileResponse)
def get_student_page():
    return FileResponse("templates/student.html")

@app.get("/teacher", response_class=FileResponse)
def get_teacher_page():
    return FileResponse("templates/teacher.html")

@app.get("/head", response_class=FileResponse)
def get_head_page():
    return FileResponse("templates/head.html")

@app.get("/admin", response_class=FileResponse)
def get_admin_page():
    return FileResponse("templates/admin.html")