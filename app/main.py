from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes.candidate_jobs import router as candidate_jobs_router
from app.api.routes.frontend import router as frontend_router
from app.api.routes.health import router as health_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.profile import router as profile_router
from app.api.routes.resumes import router as resumes_router
from app.api.routes.workspace import router as workspace_router
from app.infrastructure.config.settings import get_settings
from app.infrastructure.auth import AuthenticationError, SupabaseAuthService
from app.api.dependencies import get_database

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")


@app.middleware("http")
async def authenticate_request(request, call_next):
    public_paths = {"/", "/health", "/auth/config", "/docs", "/openapi.json"}
    if request.url.path in public_paths or request.url.path.startswith("/static/"):
        return await call_next(request)

    database = get_database()
    user_id = "local-development-user"
    if settings.auth_required:
        authorization = request.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            return JSONResponse(status_code=401, content={"detail": {"code": "authentication_required", "message": "请先登录"}})
        try:
            current_user = SupabaseAuthService(settings).get_user(authorization.removeprefix("Bearer ").strip())
        except AuthenticationError:
            return JSONResponse(status_code=401, content={"detail": {"code": "invalid_session", "message": "登录已失效，请重新登录"}})
        user_id = current_user.id
        request.state.user = current_user

    token = database.set_current_user(user_id)
    try:
        return await call_next(request)
    finally:
        database.reset_current_user(token)
app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "frontend"), name="static")
app.include_router(frontend_router)
app.include_router(health_router)
app.include_router(profile_router)
app.include_router(resumes_router)
app.include_router(candidate_jobs_router)
app.include_router(jobs_router)
app.include_router(workspace_router)
