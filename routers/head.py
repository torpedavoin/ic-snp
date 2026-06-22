from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db
import models

router = APIRouter(prefix="/api/head", tags=["Кабінет Завідувача Кафедри"])


def fix_legacy_statuses(db: Session):
    try:
        db.execute(text("UPDATE topics SET status = 'PENDING' WHERE status = 'На розгляді'"))
        db.commit()
    except Exception:
        db.rollback()


@router.get("/dashboard-stats")
def get_head_dashboard_stats(db: Session = Depends(get_db)):
    try:
        fix_legacy_statuses(db)
        
        total_students = db.query(models.User).filter(models.User.role == "student").count()
        chosen_topics = db.query(models.Project).count()
        
        review_topics = db.query(models.Topic).filter(
            models.Topic.status.in_(["PENDING", "PENDING_CUSTOM"])
        ).count()
        
        defended = db.query(models.Project).filter(models.Project.status == "DEFENDED").count()
        
        return {
            "total_students": total_students,
            "chosen_topics": chosen_topics,
            "review_topics": review_topics,
            "defended_topics": defended
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Помилка збору статистики кафедри: {str(e)}"
        )


@router.get("/topics-review")
def get_topics_for_head_review(db: Session = Depends(get_db)):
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


@router.get("/teachers-quotas")
def get_teachers_quotas_registry(db: Session = Depends(get_db)):
    teachers = db.query(models.User).filter(models.User.role == "teacher").all()
    result = []
    
    for t in teachers:
        taken_slots = db.query(models.Project).join(
            models.Topic, models.Project.topic_id == models.Topic.id
        ).filter(models.Topic.teacher_id == t.id).count()
        
        max_quota = getattr(t, "max_quota", 6)
        
        result.append({
            "id": int(t.id),
            "full_name": str(t.full_name),
            "position": str(getattr(t, "position", "Викладач кафедри")),
            "taken_slots": int(taken_slots),
            "max_quota": int(max_quota) if max_quota else 6
        })
    return result


@router.post("/teachers/{teacher_id}/quota")
def update_teacher_quota_by_head(teacher_id: int, max_slots: int, db: Session = Depends(get_db)):
    teacher = db.query(models.User).filter(models.User.id == teacher_id, models.User.role == "teacher").first()
    if not teacher:
        raise HTTPException(status_code=404, detail="Викладача не знайдено")
    
    if hasattr(teacher, 'max_quota'):
        teacher.max_quota = max_slots
    db.commit()
    return {"status": "success", "message": "Квоту навантаження успішно змінено"}