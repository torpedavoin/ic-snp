from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Для локальної розробки та тестування використовуємо легку вбудовану БД SQLite.
# Вона автоматично створиться у вигляді файлу "ic_snp.db" прямо у вашій папці.
SQLALCHEMY_DATABASE_URL = "sqlite:///./ic_snp.db"

# Створюємо двигун (Engine) для підключення до бази даних.
# Параметр check_same_thread потрібен виключно для роботи SQLite у FastAPI.
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

# Створюємо фабрику сесій. Через ці сесії ми будемо робити запити (додавати теми, студентів тощо).
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Допоміжний інструмент (генератор) для відкриття/закриття сесії бази даних при кожному запиті
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()