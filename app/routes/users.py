from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse
from app.services.auth import hash_password
from app.services.rate_limit import register_limiter
from app.dependencies import get_current_user

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(user: UserCreate, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "?"
    wait = register_limiter.seconds_remaining(db, ip)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Muitas tentativas de cadastro. Aguarde {wait} segundos.",
        )
    register_limiter.register_attempt(db, ip)
    existing_user = db.query(User).filter(User.email == user.email).first()
    if existing_user:
        # Mensagem genérica: não confirma se o email já tem conta.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não foi possível concluir o cadastro com esses dados.",
        )
    new_user = User(
        name=user.name,
        email=user.email,
        password=hash_password(user.password),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
