from fastapi import APIRouter, Depends, HTTPException, Form
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db
import models

router = APIRouter(prefix="/api/teacher", tags=["Кабінет Викладача"])

def fix_legacy_statuses(db: Session):
    try:
        db.execute(text("UPDATE topics SET status = 'PENDING' WHERE status = 'На розгляді'"))
        db.execute(text("UPDATE topics SET status = 'FREE' WHERE status = 'Вільна'"))
        db.commit()
    except Exception:
        db.rollback()

@router.get("/my-students/{teacher_id}")
def get_teacher_students_projects(teacher_id: int, db: Session = Depends(get_db)):
    fix_legacy_statuses(db)
    
    topics = db.query(models.Topic).filter(models.Topic.teacher_id == teacher_id).all()
    topic_ids = [t.id for t in topics]
    
    projects = db.query(models.Project).filter(models.Project.topic_id.in_(topic_ids)).all() if topic_ids else []
    result = []
    
    for p in projects:
        # Шукаємо саме користувача з роллю student
        student = db.query(models.User).filter(
            models.User.id == p.student_id, 
            models.User.role == "student"
        ).first()
        
        topic = db.query(models.Topic).filter(models.Topic.id == p.topic_id).first()
        
        result.append({
            "project_id": int(p.id),
            "student_name": student.full_name if student else "Невідомий студент",
            "group_name": getattr(student, "group_name", "441-ПП"),
            "topic_title": topic.title if topic else "Тема відсутня",
            "status": str(p.status.value) if hasattr(p.status, 'value') else str(p.status),
            "final_grade": p.final_grade or 0
        })
    return result

@router.get("/my-topics/{teacher_id}")
def get_teacher_topics(teacher_id: int, db: Session = Depends(get_db)):
    fix_legacy_statuses(db)
    
    topics = db.query(models.Topic).filter(models.Topic.teacher_id == teacher_id).all()
    result = []
    for t in topics:
        project = db.query(models.Project).filter(models.Project.topic_id == t.id).first()
        student = db.query(models.User).filter(models.User.id == project.student_id).first() if project else None
        
        result.append({
            "id": int(t.id),
            "title": str(t.title),
            "description": str(t.description) if t.description else "",
            "level": str(getattr(t, "education_level", getattr(t, "level", "bachelor"))),
            "status": "Зайнята" if project else "Вільна",
            "student_name": student.full_name if student else ""
        })
    return result

@router.post("/create-topic")
def teacher_create_topic(
    teacher_id: int = Form(...),
    title: str = Form(...), 
    description: str = Form(...), 
    level: str = Form(...), 
    db: Session = Depends(get_db)
):
    new_topic = models.Topic(
        title=title.strip(),
        description=description.strip(),
        status="PENDING",
        teacher_id=teacher_id
    )
    if hasattr(models.Topic, 'level'):
        new_topic.level = level
    elif hasattr(models.Topic, 'education_level'):
        new_topic.education_level = level
        
    db.add(new_topic)
    db.commit()
    return {"status": "success", "message": "Тему надіслано на модерацію"}

@router.get("/initiative-requests/{teacher_id}")
def get_student_initiative_requests(teacher_id: int, db: Session = Depends(get_db)):
    fix_legacy_statuses(db)
    
    topics = db.query(models.Topic).filter(models.Topic.teacher_id == teacher_id).all()
    
    result = []
    for t in topics:
        t_status = str(t.status.value) if hasattr(t.status, 'value') else str(t.status)
        if t_status in ["PENDING", "RESERVED"]:
            project = db.query(models.Project).filter(models.Project.topic_id == t.id).first()
            if not project:
                # Впевнимось, що шукаємо саме студента
                student = db.query(models.User).filter(
                    models.User.id == getattr(t, "student_id", -1),
                    models.User.role == "student"
                ).first()
                result.append({
                    "id": int(t.id),
                    "title": str(t.title),
                    "description": str(t.description) if t.description else "",
                    "student_name": student.full_name if student else "Ініціативний студент",
                    "level": str(getattr(t, "level", "bachelor"))
                })
    return result

@router.post("/respond-initiative/{topic_id}")
def respond_to_student_initiative(topic_id: int, action: str, db: Session = Depends(get_db)):
    topic = db.query(models.Topic).filter(models.Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Заявку не знайдено")
        
    if action == "approve":
        topic.status = "RESERVED"
        new_project = models.Project(
            student_id=getattr(topic, "student_id", 0),
            topic_id=topic.id,
            status="IN_PROGRESS"
        )
        db.add(new_project)
    else:
        topic.status = "FREE"
        
    db.commit()
    return {"status": "success", "message": "Рішення зафіксовано"}

@router.post("/update-topic/{topic_id}")
def update_teacher_topic(
    topic_id: int,
    title: str = Form(...),
    description: str = Form(...),
    db: Session = Depends(get_db)
):
    # Шукаємо тему
    topic = db.query(models.Topic).filter(models.Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Тему не знайдено")
    
    # Перевіряємо, чи тема не зайнята проєктом
    project = db.query(models.Project).filter(models.Project.topic_id == topic.id).first()
    if project:
        raise HTTPException(status_code=400, detail="Не можна редагувати тему, яка вже закріплена за студентом")
    
    # Оновлюємо поля
    topic.title = title.strip()
    topic.description = description.strip()
    
    db.commit()
    return {"status": "success", "message": "Дані теми успішно оновлено"}