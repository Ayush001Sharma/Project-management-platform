import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import DEV_SECRET_KEY, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, setup_logging
from app.routers import auth, dashboard, project_members, project_tasks, projects, tasks
from app.schemas.common import ApiResponse, success_response

settings = get_settings()
setup_logging(settings)

if settings.SECRET_KEY == DEV_SECRET_KEY:
    logging.getLogger("app").warning(
        "Using the development-only SECRET_KEY. Fine for local use; set a real one for production."
    )

app = FastAPI(title=settings.APP_NAME, docs_url="/docs", redoc_url="/redoc")

app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS_LIST,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth.router, prefix="/api")
app.include_router(projects.router, prefix="/api")
app.include_router(project_members.router, prefix="/api")
app.include_router(project_tasks.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")


@app.get("/health", tags=["Health"], response_model=ApiResponse[dict])
def health() -> ApiResponse[dict]:
    return success_response({"status": "healthy"}, "OK")
