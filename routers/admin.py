import io
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db
import models

router = APIRouter(prefix="/api/admin", tags=["Admin / ДЕК"])


def fix_legacy_statuses(db: Session):
    try:
        db.execute(text("UPDATE topics SET status = 'PENDING' WHERE status = 'На розгляді'"))
        db.execute(text("UPDATE topics SET status = 'FREE' WHERE status = 'Вільна'"))
        db.execute(text("UPDATE topics SET status = 'REJECTED' WHERE status = 'Відхилено'"))
        db.commit()
    except Exception:
        db.rollback()


@router.get("/dashboard-stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    try:
        fix_legacy_statuses(db)
        total_students = db.query(models.User).filter(models.User.role == "student").count()
        total_projects = db.query(models.Project).count()
        ready_for_defense = db.query(models.Project).filter(models.Project.status == "READY_FOR_DEFENSE").count()
        defended = db.query(models.Project).filter(models.Project.status == "DEFENDED").count()
        
        return {
            "total_students": total_students,
            "total_projects": total_projects,
            "ready_for_defense": ready_for_defense,
            "defended": defended
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Помилка збору аналітики ДЕК: {str(e)}"
        )


@router.get("/all-projects")
def get_all_projects_registry(db: Session = Depends(get_db)):
    fix_legacy_statuses(db)
    projects = db.query(models.Project).all()
    result = []
    
    for p in projects:
        student = db.query(models.User).filter(models.User.id == p.student_id).first()
        topic = db.query(models.Topic).filter(models.Topic.id == p.topic_id).first()
        
        teacher_id = None
        if topic:
            teacher_id = getattr(topic, "teacher_id", getattr(topic, "user_id", None))
            
        teacher = db.query(models.User).filter(models.User.id == teacher_id).first() if teacher_id else None
        p_status = str(p.status.value) if hasattr(p.status, 'value') else str(p.status)
        
        result.append({
            "project_id": int(p.id),
            "student_name": student.full_name if student else "Невідомий студент",
            "teacher_name": teacher.full_name if teacher else "Не призначено",
            "topic_title": topic.title if topic else "Тема відсутня",
            "status": p_status,
            "final_grade": int(p.final_grade) if p.final_grade else 0
        })
    return result


@router.post("/project/{project_id}/defend")
def defend_project(project_id: int, grade: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Проєкт не знайдено")
        
    if grade < 0 or grade > 100:
        raise HTTPException(status_code=400, detail="Оценивание должно быть от 0 до 100")
        
    project.final_grade = grade
    
    if hasattr(models, 'ProjectStatus') and hasattr(models.ProjectStatus, 'DEFENDED'):
        project.status = models.ProjectStatus.DEFENDED
    else:
        project.status = "DEFENDED"
        
    db.commit()
    return {"status": "success", "message": f"Проєкт успішно оцінено на {grade} балів"}


@router.get("/topics-review")
def get_topics_for_review(db: Session = Depends(get_db)):
    fix_legacy_statuses(db)
    topics = db.query(models.Topic).all()
    result = []
    for t in topics:
        t_status = str(t.status.value) if hasattr(t.status, 'value') else str(t.status)
        if t_status in ["PENDING", "PENDING_CUSTOM"]:
            teacher_id = getattr(t, "teacher_id", getattr(t, "user_id", None))
            teacher = db.query(models.User).filter(models.User.id == teacher_id).first() if teacher_id else None
            result.append({
                "id": int(t.id),
                "title": str(t.title),
                "description": str(t.description) if t.description else "",
                "level": str(getattr(t, "education_level", getattr(t, "level", "bachelor"))),
                "teacher_name": teacher.full_name if teacher else "Невідомий викладач"
            })
    return result


@router.post("/topics/{topic_id}/approve")
def approve_topic(topic_id: int, db: Session = Depends(get_db)):
    topic = db.query(models.Topic).filter(models.Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Тему не знайдено")
    
    topic.status = "FREE"
    db.commit()
    return {"message": "Тему успішно затверджено"}


@router.post("/topics/{topic_id}/reject")
def reject_topic(topic_id: int, db: Session = Depends(get_db)):
    topic = db.query(models.Topic).filter(models.Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Тему не знайдено")
    
    topic.status = "REJECTED"
    db.commit()
    return {"message": "Тему відхилено"}


@router.get("/teachers")
def get_all_teachers_registry(db: Session = Depends(get_db)):
    teachers = db.query(models.User).filter(models.User.role == "teacher").all()
    return [
        {
            "id": int(t.id),
            "full_name": str(t.full_name),
            "position": str(getattr(t, "position", "Викладач кафедри"))
        } for t in teachers
    ]


@router.post("/teachers/{teacher_id}/quota")
def update_teacher_quota(teacher_id: int, max_slots: int, db: Session = Depends(get_db)):
    teacher = db.query(models.User).filter(models.User.id == teacher_id, models.User.role == "teacher").first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Викладача не знайдено")
    
    if hasattr(teacher, 'max_quota'):
        teacher.max_quota = max_slots
    db.commit()
    return {"message": "Квоту успішно змінено"}


@router.get("/all-users")
def get_all_users_for_ghost_mode(db: Session = Depends(get_db)):
    users = db.query(models.User).all()
    return [
        {
            "id": int(u.id),
            "full_name": str(u.full_name),
            "email": str(u.email),
            "role": str(u.role.value if hasattr(u.role, 'value') else u.role),
            "group_name": str(getattr(u, "group_name", "441-ПП")) if str(u.role) == "student" else "",
            "position": str(getattr(u, "position", "Викладач кафедри")) if str(u.role) == "teacher" else ""
        } for u in users
    ]


@router.post("/create-topic")
def admin_create_topic(title: str, description: str, level: str, user_id: int, db: Session = Depends(get_db)):
    new_topic = models.Topic(
        title=title.strip(),
        description=description.strip(),
        status="FREE",
        teacher_id=user_id
    )
    
    if hasattr(models.Topic, 'education_level'):
        setattr(new_topic, 'education_level', level)
    elif hasattr(models.Topic, 'level'):
        setattr(new_topic, 'level', level)

    db.add(new_topic)
    db.commit()
    return {"status": "success", "message": "Тему успішно створено адміністратором"}


@router.post("/import-topics-file")
async def import_topics_from_file(user_id: int = Form(...), file: UploadFile = File(...), db: Session = Depends(get_db)):
    contents = await file.read()
    filename = file.filename.lower()
    
    try:
        if filename.endswith('.xlsx') or filename.endswith('.xls'):
            df = pd.read_excel(io.BytesIO(contents))
        elif filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(contents))
        else:
            raise HTTPException(status_code=400, detail="Непідтримуваний формат файлу.")
        
        required_columns = ['title', 'description', 'level']
        for col in required_columns:
            if col not in df.columns:
                raise HTTPException(status_code=400, detail=f"Відсутня колонка '{col}'")
        
        topics_added = 0
        for _, row in df.iterrows():
            if pd.isna(row['title']) or str(row['title']).strip() == "":
                continue
                
            target_user_id = int(row['teacher_id']) if 'teacher_id' in df.columns and pd.notna(row['teacher_id']) else (int(row['user_id']) if 'user_id' in df.columns and pd.notna(row['user_id']) else user_id)
            
            new_topic = models.Topic(
                title=str(row['title']).strip(),
                description=str(row['description']).strip() if pd.notna(row['description']) else "",
                status="FREE",
                teacher_id=target_user_id
            )
            
            level_val = str(row['level']).strip().lower()
            if hasattr(models.Topic, 'education_level'):
                setattr(new_topic, 'education_level', level_val)
            elif hasattr(models.Topic, 'level'):
                setattr(new_topic, 'level', level_val)
                
            db.add(new_topic)
            topics_added += 1
            
        db.commit()
        return {"status": "success", "message": f"Успішно імпортовано тем: {topics_added}"}
        
    except HTTPException as he:
        raise he
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Помилка обробки файлу: {str(e)}")


@router.post("/project/{project_id}/archive")
def archive_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Проєкт не знайдено")
    
    project.status = "ARCHIVED"
    db.commit()
    return {"status": "success", "message": "Проєкт успішно перенесено в архів ХДУ"}


@router.post("/project/{project_id}/defend-full")
def defend_project_with_plagiarism(
    project_id: int, 
    grade: int = Query(...), 
    plagiarism: int = Query(...), 
    db: Session = Depends(get_db)
):
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Проєкт не знайдено")
        
    if grade < 0 or grade > 100 or plagiarism < 0 or plagiarism > 100:
        raise HTTPException(status_code=400, detail="Показники повинні бути від 0 до 100")
        
    project.final_grade = grade
    if hasattr(project, 'plagiarism_score'):
        project.plagiarism_score = plagiarism
        
    project.status = "DEFENDED"
    db.commit()
    return {"status": "success", "message": "Результати захисту та перевірки доброчесності внесено"}