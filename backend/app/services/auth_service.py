from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.auth import RegisterRequest

INVALID_CREDENTIALS_MESSAGE = "Invalid email or password"

# Verified against when the email is unknown, so unknown-email and wrong-password
# logins take comparable time.
_DUMMY_PASSWORD_HASH = hash_password("dummy-password-for-timing-1")


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def register_user(db: Session, data: RegisterRequest) -> User:
    if get_user_by_email(db, data.email) is not None:
        raise ConflictError("Email is already registered")

    user = User(name=data.name, email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        # Lost a race against a concurrent registration of the same email.
        db.rollback()
        raise ConflictError("Email is already registered") from exc
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = get_user_by_email(db, email)
    password_hash = user.password_hash if user is not None else _DUMMY_PASSWORD_HASH
    password_ok = verify_password(password, password_hash)
    if user is None or not password_ok:
        raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)
    return user


def create_access_token_for(user: User) -> str:
    return create_access_token(str(user.id))
