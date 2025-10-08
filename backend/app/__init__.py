try:
    # Ensure `from app import models` works for Alembic's env.py
    from . import models  # type: ignore
except Exception:
    # It's acceptable for models to be unavailable during certain build steps
    pass

try:
    # Also expose db module
    from . import db  # type: ignore
except Exception:
    pass