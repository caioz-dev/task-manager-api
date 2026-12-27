from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from database import get_db
from app.models.user import User
from app.models.revoked_token import RevokedToken
from app.schemas.user import UserLogin
from app.services.auth import verify_password, create_access_token, verify_token
from app.services.rate_limit import login_limiter
from app.dependencies import get_current_user, oauth2_scheme

router = APIRouter(prefix="/auth", tags=["Auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def _check_login_limit(request: Request, db: Session) -> str:
    ip = _client_ip(request)
    wait = login_limiter.seconds_remaining(db, ip)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Muitas tentativas de login. Aguarde {wait} segundos.",
        )
    return ip


@router.post("/login")
def login(credentials: UserLogin, request: Request, db: Session = Depends(get_db)):
    ip = _check_login_limit(request, db)
    user = db.query(User).filter(User.email == credentials.email).first()
    if not user or not verify_password(credentials.password, user.password):
        login_limiter.register_attempt(db, ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha incorretos",
        )
    login_limiter.reset(db, ip)
    token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer"}


@router.post("/token", include_in_schema=False)
def login_swagger(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Endpoint de autenticação OAuth2 para o botão Authorize do Swagger."""
    ip = _check_login_limit(request, db)
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password):
        login_limiter.register_attempt(db, ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha incorretos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    login_limiter.reset(db, ip)
    token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer"}


@router.post("/logout")
def logout(
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoga o token atual. Ele deixa de valer até expirar sozinho (30 min)."""
    payload = verify_token(token) or {}
    jti = payload.get("jti")
    exp = payload.get("exp")
    if jti and exp:
        agora = datetime.now(timezone.utc).replace(tzinfo=None)
        db.query(RevokedToken).filter(RevokedToken.expires_at < agora).delete(synchronize_session=False)
        if not db.get(RevokedToken, jti):
            expira = datetime.fromtimestamp(exp, tz=timezone.utc).replace(tzinfo=None)
            db.add(RevokedToken(jti=jti, expires_at=expira))
        db.commit()
    return {"detail": "Logout realizado"}
