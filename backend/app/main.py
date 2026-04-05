"""
FastAPI application entry point.
Backend for Explainable Multi-Agent KG for Indian Agricultural Decision Support.
"""
import asyncio
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.routes import router
from app.auth import init_db, get_current_user
from app.auth.routes import router as auth_router
from app.config import settings
from app.kg.neo4j_client import get_neo4j_client
from app.utils.exceptions import AgriKGException
from app.utils.logger import get_logger, setup_logging

# Setup logging
setup_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)

# Rate limiter
limiter = Limiter(key_func=get_remote_address)


async def _warm_ner_model() -> None:
    """Warm up NER service in the background to avoid first-query latency."""
    try:
        from app.nlp.ner_model_extractor import _get_ner_pipeline

        ready = await asyncio.to_thread(_get_ner_pipeline)
        if ready:
            logger.info("NER service is reachable")
        else:
            logger.warning("NER service is not reachable (will use FAISS fallback)")
    except Exception as e:
        logger.warning("NER warm-up failed (will use FAISS fallback)", error=str(e))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    logger.info("Starting AGRI-KG-IR backend")
    # Initialise user database
    init_db()
    logger.info("User database initialised")
    # Start NER warm-up in background so auth endpoints are responsive immediately.
    app.state.ner_warmup_task = asyncio.create_task(_warm_ner_model())
    try:
        # Test Neo4j connection
        client = get_neo4j_client()
        client.connect()
        logger.info("Neo4j connection established")
    except Exception as e:
        logger.error("Neo4j connection failed", error=str(e))
    yield
    logger.info("Shutting down AGRI-KG-IR backend")
    try:
        client = get_neo4j_client()
        client.close()
    except Exception:
        pass


app = FastAPI(
    title="AGRI-KG-IR",
    description="Explainable Multi-Agent Knowledge Graph–Based Information Retrieval for Indian Agricultural Decision Support",
    version="1.0.0",
    lifespan=lifespan,
)

# Initialize NER pipeline on startup — handled inside lifespan above
# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.LOG_LEVEL == "DEBUG" else ["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Request ID middleware
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add request ID for tracing."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = str(round(process_time, 4))
    logger.info(
        "Request processed",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        process_time=round(process_time, 4),
        request_id=request_id,
    )
    return response

# Global exception handler
@app.exception_handler(AgriKGException)
async def agri_kg_exception_handler(request: Request, exc: AgriKGException):
    """Handle custom exceptions."""
    logger.error(
        "AgriKGException",
        error=exc.message,
        status_code=exc.status_code,
        path=request.url.path,
        request_id=getattr(request.state, "request_id", None),
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.message,
            "request_id": getattr(request.state, "request_id", None),
        },
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    logger.exception(
        "Unexpected error",
        error=str(exc),
        path=request.url.path,
        request_id=getattr(request.state, "request_id", None),
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal server error",
            "request_id": getattr(request.state, "request_id", None),
        },
    )

# Public auth routes (no JWT required)
app.include_router(auth_router)

# All other routes require a valid JWT Bearer token
app.include_router(router, prefix="", tags=["query"], dependencies=[Depends(get_current_user)])


@app.get("/health")
async def health():
    """Health check endpoint."""
    checks = {"status": "ok", "timestamp": time.time()}
    try:
        client = get_neo4j_client()
        client.connect()
        checks["neo4j"] = "connected"
    except Exception as e:
        checks["neo4j"] = f"error: {str(e)}"
        checks["status"] = "degraded"
    return checks
