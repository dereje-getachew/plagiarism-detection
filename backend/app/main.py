from fastapi import FastAPI, Depends, Request
from sqlalchemy.orm import Session
from app import db, redis_client
from app.auth import router as auth_router, get_current_user
from fastapi.responses import JSONResponse
import logging, traceback
import logging
app = FastAPI(title="Academic Assignment Helper API")
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s")
logger = logging.getLogger(__name__)
# Register routes
from . import rag_service
app.include_router(rag_service.router)
app.include_router(auth_router)
from app.assignments import router as assignments_router
app.include_router(assignments_router)
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"➡️  {request.method} {request.url}")
    try:
        response = await call_next(request)
        logger.info(f"⬅️  {response.status_code} {request.url}")
        return response
    except Exception as e:
        # logs full traceback to console
        logger.exception(f"❌ Error handling request {request.method} {request.url}: {e}")
        raise


@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/test-db")
def test_db(session: Session = Depends(db.get_db)):
    try:
        session.execute("SELECT 1")
        return {"db": "ok"}
    except Exception as e:
        return {"db": "error", "detail": str(e)}

@app.get("/test-redis")
def test_redis():
    try:
        redis_client.set_key("health_check", "ok", ex=10)
        v = redis_client.get_key("health_check")
        return {"redis": "ok", "value": v}
    except Exception as e:
        return {"redis": "error", "detail": str(e)}

@app.get("/me")
def read_users_me(current_user = Depends(get_current_user)):
    return {"email": current_user.email, "id": current_user.id}

# Debug exception handler to surface real errors during development
@app.exception_handler(Exception)
async def debug_exception_handler(request, exc):
    logging.exception("Unhandled exception while handling request")
    tb = traceback.format_exc()
    return JSONResponse(status_code=500, content={"detail": "internal_server_error", "error": str(exc), "trace": tb})
logging.basicConfig(level=logging.DEBUG)