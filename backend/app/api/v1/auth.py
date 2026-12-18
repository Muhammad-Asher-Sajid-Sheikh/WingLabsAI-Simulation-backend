
from fastapi import APIRouter, Depends, HTTPException, status
import jwt
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    decode_password_reset_token,
    hash_password,
    verify_google_id_token,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import (
    ChangePasswordIn,
    ForgotPasswordIn,
    GoogleLoginIn,
    LoginIn,
    RegisterIn,
    ResetPasswordIn,
    TokenOut,
)
from app.services.email import send_password_reset_email

router = APIRouter(prefix="/auth", tags=["auth"])


# Email-only request schema
class CheckEmailIn(BaseModel):
    email: EmailStr


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        timezone=payload.timezone,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenOut(access_token=create_access_token(str(user.id)))


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or user.hashed_password is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    return TokenOut(access_token=create_access_token(str(user.id)))


# Check if email exists
@router.post("/check-email")
def check_email(payload: CheckEmailIn, db: Session = Depends(get_db)):
    email = payload.email.lower()

    user = db.scalar(
        select(User).where(
            User.email == email,
            User.is_active == True
        )
    )

    if user is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "User not found"
        )

    return {
        "success": True,
        "id": user.id
    }


@router.post("/google", response_model=TokenOut)
def google_login(payload: GoogleLoginIn, db: Session = Depends(get_db)):
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Google login is not configured")

    try:
        google_payload = verify_google_id_token(payload.id_token, settings.GOOGLE_CLIENT_ID)
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid Google ID token") from exc

    if not google_payload.get("email") or google_payload.get("email_verified") is not True:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "A verified Google email is required")

    email = str(google_payload["email"]).lower()
    google_id = str(google_payload["sub"])

    user = db.scalar(select(User).where(User.google_id == google_id))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            user.google_id = google_id

    if user is None:
        full_name = str(google_payload.get("name") or email.split("@", 1)[0]).strip()
        user = User(
            email=email,
            full_name=full_name[:120] or email,
            hashed_password=None,
            timezone=settings.DEFAULT_TIMEZONE,
            auth_provider="google",
            google_id=google_id,
        )
        db.add(user)

    db.commit()
    db.refresh(user)
    return TokenOut(access_token=create_access_token(str(user.id)))


@router.post("/change-password")
def change_password(
    payload: ChangePasswordIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.hashed_password is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This account does not have a local password")
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    if payload.new_password == payload.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "New password must be different from the current password")

    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordIn, db: Session = Depends(get_db)):
    generic_message = {"message": "If that email is registered, a password reset link has been sent."}
    user = db.scalar(select(User).where(User.email == payload.email.lower()))

    if user is not None and user.is_active and user.hashed_password is not None:
        token = create_password_reset_token(str(user.id))
        send_password_reset_email(user.email, token)

    return generic_message


@router.post("/reset-password")
def reset_password(payload: ResetPasswordIn, db: Session = Depends(get_db)):
    try:
        token_payload = decode_password_reset_token(payload.token)
        user_id = int(token_payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired password reset token")

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired password reset token")

    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password has been reset successfully."}
