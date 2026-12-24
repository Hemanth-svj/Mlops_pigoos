"""Authentication, user management, and logout endpoints."""

from __future__ import annotations

from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.app.core.permissions import (
    ROLE_ADMIN,
    get_current_user,
    get_optional_current_user,
    oauth2_scheme,
    require_roles,
)
from backend.app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    revoke_token,
    verify_password,
)
from backend.app.dependencies import get_db
from backend.app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
    UserRoleUpdate,
    UserStatusUpdate,
)
from backend.app.schemas.common import MessageResponse
from backend.app.services.audit_service import record_audit_log
from database.models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get(
    "/bootstrap-status",
    summary="Check whether an initial administrator account has been created",
)
def get_bootstrap_status(db: Session = Depends(get_db)) -> dict[str, bool]:
    """Return whether at least one user exists without exposing user details."""
    return {"has_users": db.query(User).count() > 0}


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user (bootstrap first admin or Admin-only)",
)
def register_user(
    payload: UserRegisterRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> User:
    """Restrict registration: allows initial admin bootstrap only when users table is empty;
    afterward requires an authenticated admin user.
    """
    existing_user_count = db.query(User).count()

    if existing_user_count == 0:
        if payload.role != ROLE_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Initial setup account must use role 'admin'.",
            )
    else:
        if current_user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Administrator authentication is required to register new users.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if current_user.role != ROLE_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators may register new user accounts.",
            )

    duplicate = (
        db.query(User)
        .filter(or_(User.username == payload.username, User.email == payload.email))
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this username or email already exists.",
        )

    new_user = User(
        username=payload.username.strip(),
        email=payload.email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(new_user)
    db.flush()

    record_audit_log(
        db,
        user_id=current_user.id if current_user else new_user.id,
        action="register",
        entity_type="users",
        entity_id=new_user.id,
        details={"username": new_user.username, "role": new_user.role},
    )
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post("/login", response_model=TokenResponse, summary="Authenticate and issue JWT token")
async def login_user(request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate via JSON body or OAuth2 form data and return a JWT access token."""
    content_type = request.headers.get("content-type", "").lower()
    if "application/x-www-form-urlencoded" in content_type:
        raw_body = (await request.body()).decode("utf-8")
        form_data = parse_qs(raw_body)
        username = str(form_data.get("username", [""])[0]).strip()
        password = str(form_data.get("password", [""])[0])
    elif "multipart/form-data" in content_type:
        form = await request.form()
        username = str(form.get("username", "")).strip()
        password = str(form.get("password", ""))
    else:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid login request payload.",
            ) from exc
        parsed = UserLoginRequest.model_validate(body)
        username = parsed.username.strip()
        password = parsed.password

    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Username and password are required.",
        )

    user = (
        db.query(User)
        .filter(or_(User.username == username, User.email == username.lower()))
        .first()
    )
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated. Contact an administrator.",
        )

    access_token, _jti, expires_in = create_access_token(
        subject=user.username,
        user_id=user.id,
        role=user.role,
    )
    record_audit_log(
        db,
        user_id=user.id,
        action="login",
        entity_type="users",
        entity_id=user.id,
        details={"username": user.username},
    )
    db.commit()

    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse, summary="Get authenticated user profile")
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.post("/logout", response_model=MessageResponse, summary="Revoke current JWT access token")
def logout_user(
    token: str | None = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    if token:
        payload = decode_access_token(token)
        jti = payload.get("jti")
        exp = payload.get("exp")
        if jti and exp:
            revoke_token(str(jti), float(exp))

    record_audit_log(
        db,
        user_id=current_user.id,
        action="logout",
        entity_type="users",
        entity_id=current_user.id,
        details={"username": current_user.username},
        commit=True,
    )
    return MessageResponse(message="Logged out successfully.")


@router.get("/users", response_model=list[UserResponse], summary="List all portal users (Admin)")
def list_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(ROLE_ADMIN)),
) -> list[User]:
    return db.query(User).order_by(User.id.asc()).all()


@router.patch(
    "/users/{user_id}/status",
    response_model=UserResponse,
    summary="Activate or deactivate a user account (Admin)",
)
def update_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(ROLE_ADMIN)),
) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == admin_user.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own active account.",
        )

    user.is_active = payload.is_active
    record_audit_log(
        db,
        user_id=admin_user.id,
        action="user_status_change",
        entity_type="users",
        entity_id=user.id,
        details={"is_active": payload.is_active},
    )
    db.commit()
    db.refresh(user)
    return user


@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
    summary="Update a user's RBAC role (Admin)",
)
def update_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(ROLE_ADMIN)),
) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == admin_user.id and payload.role != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot demote their own active account.",
        )

    old_role = user.role
    user.role = payload.role
    record_audit_log(
        db,
        user_id=admin_user.id,
        action="user_role_change",
        entity_type="users",
        entity_id=user.id,
        details={"old_role": old_role, "new_role": payload.role},
    )
    db.commit()
    db.refresh(user)
    return user
