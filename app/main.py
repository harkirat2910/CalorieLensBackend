from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict
from sqlmodel import Session, select
import os

from .config import get_settings
from .db import engine, init_db, get_session as db_get_session, Meal, Ingredient
from .ml import IngredientTagger  # ingredient, multi-label
from .nutrition import nutrition_for

settings = get_settings()
app = FastAPI(title=settings.APP_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=getattr(settings, "CORS_ORIGINS", ["http://localhost:5173", "http://127.0.0.1:5173"]),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = (getattr(settings, "API_PREFIX", "/api").rstrip("/") or "/api")
UPLOAD_DIR = getattr(settings, "UPLOAD_DIR", os.path.join(os.getcwd(), "uploads"))

def get_session():
    # Use your db.py session factory but ensure context/close behavior
    with db_get_session() as session:
        yield session

@app.on_event("startup")
def on_startup():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    init_db()
    # Warm up model (can be lazy). CLIP ingredient tagger:
    global _tagger
    _tagger = IngredientTagger()

@app.get(f"{API_PREFIX}/healthz")
def healthz():
    return {"status": "ok", "app": settings.APP_NAME}

@app.get(f"{API_PREFIX}/ping")
def ping():
    return {"message": "pong"}

# --------- Response Schemas ---------
class IngredientOut(BaseModel):
    id: str
    meal_id: str
    name: str
    confidence: float
    grams: float
    kcal: float
    protein_g: float
    fat_g: float
    carb_g: float
    model_config = ConfigDict(from_attributes=True)

class MealOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    status: str
    image_path: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class MealResult(BaseModel):
    meal: MealOut
    ingredients: List[IngredientOut]
    totals: dict

# ---------- Ingredient recognition endpoint ----------
@app.post(f"{API_PREFIX}/recognize", response_model=MealResult)
async def recognize(
    file: UploadFile = File(...),
    title: str = Form("Untitled Meal"),
    session: Session = Depends(get_session),
):
    # Save upload
    ext = os.path.splitext(file.filename or "")[1].lower() or ".jpg"
    meal_id = str(uuid.uuid4())
    image_path = os.path.join(UPLOAD_DIR, f"{meal_id}{ext}")
    with open(image_path, "wb") as f:
        f.write(await file.read())

    # Create meal record
    meal = Meal(
        id=meal_id,
        title=title or "Untitled Meal",
        created_at=datetime.utcnow(),
        status="PROCESSING",
        image_path=image_path,
    )
    session.add(meal)
    session.commit()
    session.refresh(meal)

    # Run ingredient tagger (multi-label)
    preds = _tagger.predict(image_path, topk=8, threshold=0.24)  # List[(ingredient, score)]

    # Heuristic grams per item: distribute 250g by confidence
    base_total = 250.0
    total_score = sum(p for _, p in preds) or 1.0

    ingredients_out: List[IngredientOut] = []
    totals = {"kcal": 0.0, "protein_g": 0.0, "fat_g": 0.0, "carb_g": 0.0}

    for name, score in preds:
        grams = round(base_total * (score / total_score), 1)
        kcal, protein, fat, carbs = nutrition_for(name, grams)

        ing = Ingredient(
            id=str(uuid.uuid4()),
            meal_id=meal_id,
            name=name,
            confidence=float(round(score, 3)),
            area_px=0,
            area_cm2=0.0,
            volume_cm3=0.0,
            grams=grams,
            kcal=kcal,
        )
        session.add(ing)
        session.commit()
        session.refresh(ing)

        ingredients_out.append(IngredientOut(
            id=ing.id, meal_id=ing.meal_id, name=ing.name, confidence=ing.confidence,
            grams=grams, kcal=kcal, protein_g=protein, fat_g=fat, carb_g=carbs
        ))
        totals["kcal"] += kcal
        totals["protein_g"] += protein
        totals["fat_g"] += fat
        totals["carb_g"] += carbs

    # Finalize meal
    meal.status = "DONE"
    session.add(meal)
    session.commit()
    session.refresh(meal)

    return MealResult(
        meal=MealOut.model_validate(meal),
        ingredients=ingredients_out,
        totals={k: round(v, 2) for k, v in totals.items()},
    )

# -------- Meals basic --------
@app.get(f"{API_PREFIX}/meals", response_model=List[MealOut])
def list_meals(session: Session = Depends(get_session)):
    return session.exec(select(Meal).order_by(Meal.created_at.desc())).all()

@app.get(f"{API_PREFIX}/meals/{{meal_id}}", response_model=MealOut)
def get_meal(meal_id: str, session: Session = Depends(get_session)):
    meal = session.get(Meal, meal_id)
    if not meal:
        raise HTTPException(status_code=404, detail="Meal not found")
    return meal
