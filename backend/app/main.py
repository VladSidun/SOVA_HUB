from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import accounts, finance, learning, organizations, schedule
from app.api.dependencies import protect_mutations
from app.core.config import settings
from app.core.errors import AppError, install_error_handlers
from app.db.session import get_db

app = FastAPI(title="Sova HUB", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-Sova-Request"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
install_error_handlers(app)


@app.get("/health")
def health(db: Annotated[Session, Depends(get_db)]):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        raise AppError(503, "database_unavailable") from error
    return {"status": "ok"}


api = APIRouter(prefix="/api/v1", dependencies=[Depends(protect_mutations)])
api.include_router(accounts.router)
api.include_router(organizations.router)
api.include_router(learning.router)
api.include_router(schedule.router)
api.include_router(finance.router)
api.include_router(finance.insights_router)
app.include_router(api)


@app.middleware("http")
async def api_cache_control(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response
