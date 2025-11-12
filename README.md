# Food Logging Backend — POC

FastAPI + SQLite backend that matches a simple Food-Logging flow:

- `POST /api/meals` → create a meal id
- `POST /api/meals/{mealId}/images` (multipart) → upload one image
- `POST /api/meals/{mealId}:process` → background mock ML + nutrition calc
- `GET  /api/meals/{mealId}/result` → per-ingredient breakdown + totals
- `GET  /api/healthz` → liveness

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for Swagger.

## Example with `curl`

```bash
# 1) Create meal
MEAL=$(curl -s -X POST http://127.0.0.1:8000/api/meals -H "Content-Type: application/json" -d '{"title":"Lunch"}' | jq -r .id)

# 2) Upload image
curl -s -X POST -F "file=@/path/to/your.jpg" http://127.0.0.1:8000/api/meals/$MEAL/images

# 3) Start processing
curl -s -X POST http://127.0.0.1:8000/api/meals/$MEAL:process

# 4) Get result
curl -s http://127.0.0.1:8000/api/meals/$MEAL/result | jq
```

## AWS (quick path)

- Build container: `docker build -t foodlog-backend:poctag .`
- Push to ECR and deploy on **App Runner** or **ECS Fargate** (no code changes needed).
- Add `CORS_ORIGINS` env var for your frontend domain.
- For S3 uploads and real ML, replace `/images` endpoint with presigned S3 upload and call a SageMaker endpoint inside `process_meal`.

## Notes

- `ml.py` uses a **mock detector** for POC. Swap with YOLO/Mask-RCNN and compute real masks/areas.
- `nutrition.py` has tiny, illustrative tables; replace with a proper nutrition database.
- DB is SQLite in the container; for shared deployments use RDS Postgres and point `DB_URL` to it.
