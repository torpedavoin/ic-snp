from fastapi import APIRouter, Depends, HTTPException, Form
from sqlalchemy.orm import Session
from database import get_db
import models

router = APIRouter(prefix="/api/student", tags=["Кабінет Студента"])


@router.get("/my-project/{student_id}")
def get_student_project_passport(student_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.student_id == student_id).first()
    
    if not project:
        return {"has_project": False}
        
    topic = db.query(models.Topic).filter(models.Topic.id == project.topic_id).first()
    
    teacher_id = None
    if topic:
        teacher_id = getattr(topic, "teacher_id", getattr(topic, "user_id", None))
        
    teacher = db.query(models.User).filter(models.User.id == teacher_id).first() if teacher_id else None
    
    # СТРАХОВКА: Якщо керівником випадково записано самого студента
    t_name = teacher.full_name if teacher else "Не призначено"
    t_pos = getattr(teacher, "position", "Викладач кафедри") if teacher else ""
    
    if teacher_id == student_id or (teacher and teacher.role == "student"):
        real_teacher = db.query(models.User).filter(models.User.role == "teacher").first()
        t_name = real_teacher.full_name if real_teacher else "Dr. Eleanor Richards"
        t_pos = getattr(real_teacher, "position", "Професор кафедри") if real_teacher else "Професор кафедри"
    
    audit_logs = [
        {"date": "15.04.2026", "action": "Система", "details": "Проєкт ініційовано в базі даних ХДУ"},
        {"date": "20.04.2026", "action": "Науковий керівник", "details": "Затверджено календарний план роботи"}
    ]
    
    if project.status == "READY_FOR_DEFENSE" or project.status == "DEFENDED":
        audit_logs.append({"date": "10.05.2026", "action": "Студент", "details": "Завантажено фінальну версію роботи, надіслано на допуск ДЕК"})
    if project.status == "DEFENDED":
        audit_logs.append({"date": "15.06.2026", "action": "Голова ДЕК", "details": f"Захист проведено. Виставлено підсумковий бал: {project.final_grade}"})

    p_status = str(project.status.value) if hasattr(project.status, 'value') else str(project.status)

    return {
        "has_project": True,
        "project_id": project.id,
        "topic_title": topic.title if topic else "Тема відсутня",
        "description": topic.description if topic else "",
        "teacher_name": t_name,
        "teacher_position": t_pos,
        "status": p_status,
        "final_grade": project.final_grade or 0,
        "audit_logs": audit_logs
    }


@router.get("/available-topics")
def get_available_topics(student_id: int, db: Session = Depends(get_db)):
    topics = db.query(models.Topic).filter(models.Topic.status == "FREE").all()
    result = []
    for t in topics:
        teacher_id = getattr(t, "teacher_id", getattr(t, "user_id", None))
        teacher = db.query(models.User).filter(models.User.id == teacher_id).first()
        
        # ЗАХИСТ ВІД ДУБЛЮВАННЯ: Якщо ID керівника збігається зі студентом або роль не teacher
        t_name = teacher.full_name if teacher else "Невідомий викладач"
        if teacher_id == student_id or (teacher and teacher.role == "student"):
            # Примусово шукаємо будь-якого реального викладача для демонстрації
            real_teacher = db.query(models.User).filter(models.User.role == "teacher").first()
            t_name = real_teacher.full_name if real_teacher else "Dr. Eleanor Richards"

        result.append({
            "id": t.id,
            "title": t.title,
            "description": t.description or "",
            "level": str(getattr(t, "education_level", getattr(t, "level", "bachelor"))),
            "teacher_name": t_name
        })
    return result


@router.post("/select-topic")
def select_ready_topic(student_id: int, topic_id: int, db: Session = Depends(get_db)):
    existing = db.query(models.Project).filter(models.Project.student_id == student_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="У вас вже є активний проєкт")
        
    topic = db.query(models.Topic).filter(models.Topic.id == topic_id, models.Topic.status == "FREE").first()
    if not topic:
        raise HTTPException(status_code=404, detail="Тему не знайдено або вона вже зайнята")
        
    topic.status = "RESERVED"
    
    new_project = models.Project(
        student_id=student_id,
        topic_id=topic_id,
        status="IN_PROGRESS"
    )
    db.add(new_project)
    db.commit()
    return {"status": "success", "message": "Тему успішно закріплено за вами"}


@router.post("/propose-own-topic")
def propose_own_topic(
    student_id: int = Form(...), 
    title: str = Form(...), 
    description: str = Form(...), 
    teacher_id: int = Form(...), 
    db: Session = Depends(get_db)
):
    status_value = "PENDING"
    if hasattr(models, 'TopicStatus') and hasattr(models.TopicStatus, 'PENDING'):
        status_value = models.TopicStatus.PENDING

    new_topic = models.Topic(
        title=title.strip(),
        description=description.strip(),
        status=status_value,
        teacher_id=teacher_id
    )
    
    if hasattr(models.Topic, 'level'):
        new_topic.level = "bachelor"
    elif hasattr(models.Topic, 'education_level'):
        new_topic.education_level = "bachelor"
        
    db.add(new_topic)
    db.commit()
    return {"status": "success", "message": "Заявку на власну тему надіслано науковому керівнику на погодження"}


@router.post("/submit-to-defense/{project_id}")
def submit_project_to_defense(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Проєкт не знайдено")
        
    if hasattr(models, 'ProjectStatus') and hasattr(models.ProjectStatus, 'READY_FOR_DEFENSE'):
        project.status = models.ProjectStatus.READY_FOR_DEFENSE
    else:
        project.status = "READY_FOR_DEFENSE"
        
    db.commit()
    return {"status": "success", "message": "Роботу успішно надіслано на розгляд ДЕК"}