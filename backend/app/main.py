from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.demo import router as demo_router
from app.api.health import router as health_router
from app.api.oral import router as oral_router
from app.api.review import router as review_router
from app.api.student import router as student_router
from app.api.teacher import router as teacher_router

app = FastAPI(title="SaysAI API", version="0.2.0", description="Local MVP API for teacher-authored oral assessment management.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Content-Type"])
app.include_router(health_router, prefix="/api")
app.include_router(demo_router, prefix="/api")
app.include_router(teacher_router, prefix="/api")
app.include_router(student_router, prefix="/api")
app.include_router(oral_router, prefix="/api")
app.include_router(review_router, prefix="/api")
