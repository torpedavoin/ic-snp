from fastapi import APIRouter, Depends, HTTPException, status, Form
from sqlalchemy.orm import Session
from database import get_db
import models

router = APIRouter(
    prefix="/api/auth",
    tags=["Авторизація"]
)

@router.post("/login")
def login(
    email: str = Form(...), 
    password: str = Form(...), 
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.email == email.strip()).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невірний email або пароль"
        )
    
    if user.password_hash != password.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невірний email або пароль"
        )
    
    role_str = user.role.value if hasattr(user.role, 'value') else str(user.role)
    
    return {
        "status": "success",
        "message": f"Успішний вхід! Вітаємо, {user.full_name}",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": role_str
        }
    }