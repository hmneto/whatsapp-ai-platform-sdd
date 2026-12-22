import logging
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.application.conversations import ConversationService
from app.config import get_settings
from app.infrastructure.database import engine as default_engine
from app.infrastructure.llm import build_provider
from app.infrastructure.repositories import SqlConversationRepository
from app.infrastructure.conversation_locks import PostgresSessionTurnLock
from app.infrastructure.seed import seed_demo_users
from app.interfaces.api.routes import router

logger = logging.getLogger("whatsapp_ai")


def create_app(engine=None, provider_name: str | None = None, provider=None) -> FastAPI:
    settings = get_settings()
    app_engine = engine or default_engine
    selected_provider = provider or build_provider(provider_name or settings.llm_provider, settings)
    service = ConversationService(
        app_engine,
        selected_provider,
        repository=SqlConversationRepository(app_engine),
        turn_lock=PostgresSessionTurnLock(),
        timeout=settings.llm_timeout_seconds,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        seed_demo_users(app_engine)
        yield

    app = FastAPI(title="WhatsApp AI Platform Conversation API", version="1.0.0", lifespan=lifespan)
    app.state.conversation_service = service
    app.include_router(router)

    @app.exception_handler(HTTPException)
    async def structured_http_error(request: Request, exc: HTTPException):
        if isinstance(exc.detail, dict) and "code" in exc.detail:
            return JSONResponse(status_code=exc.status_code, content=exc.detail, headers=exc.headers)
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"code": "invalid_message", "message": "Verifique o conteúdo enviado."})

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-Id") or str(uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response

    @app.get("/health")
    def health():
        return {"status": "ok"}

    app.mount("/static", StaticFiles(directory="app/interfaces/web/static"), name="static")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse("app/interfaces/web/static/index.html")

    return app


app = create_app()
