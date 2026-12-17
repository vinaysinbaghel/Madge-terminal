"""JWT authentication endpoints (register, login, profile)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, Watchlist
from app.schemas.api import TokenResponse, UserLogin, UserOut, UserRegister
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new user, create a default watchlist, and issue a JWT token."""
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=400, detail="Email is already registered")

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    db.add(Watchlist(user_id=user.id, name="Primary Watchlist"))
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id), {"email": user.email})
    return TokenResponse(
        access_token=token,
        user=UserOut(id=user.id, name=user.name, email=user.email),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an existing user with email and password."""
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(str(user.id), {"email": user.email})
    return TokenResponse(
        access_token=token,
        user=UserOut(id=user.id, name=user.name, email=user.email),
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return currently authenticated user profile."""
    return UserOut(id=current_user.id, name=current_user.name, email=current_user.email)
