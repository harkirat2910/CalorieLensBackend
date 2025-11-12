from typing import List, Optional
from pydantic import BaseModel

class CreateMealRequest(BaseModel):
    title: str = "Untitled Meal"

class MealResponse(BaseModel):
    id: str
    title: str
    status: str

class IngredientOut(BaseModel):
    id: str
    name: str
    confidence: float
    area_px: int
    area_cm2: float
    volume_cm3: float
    grams: float
    kcal: float

class MealResult(BaseModel):
    id: str
    title: str
    status: str
    ingredients: List[IngredientOut]
    totals: dict
    overlays: Optional[list[str]] = None  # file paths of generated overlays (POC)
