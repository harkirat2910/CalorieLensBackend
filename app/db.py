from sqlmodel import SQLModel, Field, Session, create_engine, select
from typing import Optional
from datetime import datetime

from .config import get_settings

settings = get_settings()
engine = create_engine(settings.DB_URL, echo=False)

class Meal(SQLModel, table=True):
    id: str = Field(default=None, primary_key=True)
    title: str = Field(default="Untitled Meal")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = Field(default="NEW")  # NEW, PROCESSING, DONE, ERROR
    image_path: Optional[str] = None

class Ingredient(SQLModel, table=True):
    id: str = Field(default=None, primary_key=True)
    meal_id: str = Field(index=True)
    name: str
    confidence: float
    area_px: int
    area_cm2: float
    volume_cm3: float
    grams: float
    kcal: float

def init_db():
    SQLModel.metadata.create_all(engine)

def get_session():
    return Session(engine)
