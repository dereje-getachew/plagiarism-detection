from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status, APIRouter
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, constr

from . import db, models
import os

# Router
router = APIRouter(prefix="/auth", tags=["auth"])

# Security settings
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "supersecret")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 1 day

# Password hashing: use pbkdf2_sha256 to avoid bcrypt 72-byte restriction and C extension issues
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# -------------------------
# Pydantic Schemas
# -------------------------

class RegisterRequest(BaseModel):
    email: EmailStr
    password: constr(min_length=6)  # minimum length enforced; no max
    full_name: Optional[str] = None
    student_id: Optional[str] = None

class RegisterResponse(BaseModel):
    msg: str
    user_id: int

class TokenResponse(BaseModel):
    access_token: str
    token_type: str

class LoginRequest(BaseModel):
    username: EmailStr
    password: str

# -------------------------
# Utility functions
# -------------------------

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_user_by_email(db_session: Session, email: str):
    return db_session.query(models.Student).filter(models.Student.email == email).first()

def authenticate_user(db_session: Session, email: str, password: str):
    user = get_user_by_email(db_session, email)
    if not user or not verify_password(password, user.password_hash):
        return None
    return user

# -------------------------
# Dependencies
# -------------------------

def get_current_user(token: str = Depends(oauth2_scheme), db_session: Session = Depends(db.get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = get_user_by_email(db_session, email=email)
    if user is None:
        raise credentials_exception
    return user

# -------------------------
# Routes
# -------------------------

@router.post("/register", response_model=RegisterResponse)
def register(payload: RegisterRequest, db_session: Session = Depends(db.get_db)):
    existing = get_user_by_email(db_session, payload.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed_pw = get_password_hash(payload.password)
    new_user = models.Student(
        email=payload.email,
        password_hash=hashed_pw,
        full_name=payload.full_name,
        student_id=payload.student_id
    )
    db_session.add(new_user)
    db_session.commit()
    db_session.refresh(new_user)

    return {"msg": "User registered successfully", "user_id": new_user.id}

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db_session: Session = Depends(db.get_db)):
    """Accept JSON body {"username": ..., "password": ...} for login."""
    user = authenticate_user(db_session, payload.username, payload.password)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/login/json", response_model=TokenResponse)
def login_json(payload: LoginRequest, db_session: Session = Depends(db.get_db)):
    user = authenticate_user(db_session, payload.username, payload.password)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}
