import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.agent import router as agent_router
from app.api.analytics import router as analytics_router
from app.api.businesses import router as businesses_router
from app.api.inbox import router as inbox_router
from app.api.knowledge_bases import router as knowledge_bases_router
from app.api.public_chat import router as public_chat_router
from app.api.team import router as team_router

from app.api.auth import router as auth_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.http_middleware import RequestContextMiddleware
from app.core.logging_config import configure_logging
from app.database.migrate import run_migrations
from app import models  # noqa: F401  (registers models)

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Apply pending Alembic migrations (safe for existing databases)
    if settings.auto_migrate:
        run_migrations()
        logger.info("Database migrations applied successfully.")

    yield


app = FastAPI(
    title="SupportPilot AI",
    description="Intelligent Customer Support Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)

app.include_router(auth_router)
app.include_router(businesses_router)
app.include_router(knowledge_bases_router)
app.include_router(agent_router)
app.include_router(public_chat_router)
app.include_router(team_router)
app.include_router(inbox_router)
app.include_router(analytics_router)
register_exception_handlers(app)
app.add_middleware(RequestContextMiddleware)


# Frontend communication configuration
origins = settings.cors_origin_list

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "Retry-After"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to SupportPilot AI!",
        "status": "Backend is running"
    }


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "application": "SupportPilot AI",
        "backend": "FastAPI"
    }
