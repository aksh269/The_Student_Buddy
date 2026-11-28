from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from app.db.database import (
    authenticate_user,
    create_auth_token,
    create_user,
    delete_auth_token,
    delete_user,
    get_user_by_token,
    list_users,
)

LOGGER = logging.getLogger(__name__)

auth_router = APIRouter(prefix="/auth", tags=["auth"])
user_router = APIRouter(prefix="/users", tags=["users"])


# ---------------- SCHEMAS ----------------

class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    status: str = "ok"
    token: str
    user: Dict[str, Any]


class UserResponse(BaseModel):
    id: str
    username: str
    email: Optional[str] = ""
    role: str
    created_at: Optional[str] = ""


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=4)
    role: str = Field(default="user", pattern="^(admin|user)$")
    email: Optional[str] = ""


class SimpleStatusResponse(BaseModel):
    status: str = "ok"
    message: Optional[str] = ""


# ---------------- DEPENDENCIES ----------------

def get_current_user_optional(
    authorization: Optional[str] = Header(default=None),
) -> Optional[Dict[str, Any]]:
    """Attempts to authenticate the caller from Bearer token if provided."""
    if not authorization:
        return None

    parts = authorization.split(" ")
    if len(parts) == 2 and parts[0].lower() == "bearer":
        token = parts[1].strip()
        return get_user_by_token(token)
    return None


def get_current_user(
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """Strict dependency requiring authenticated user."""
    user = get_current_user_optional(authorization)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_admin(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """Strict dependency requiring admin role."""
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required for this operation.",
        )
    return current_user


# ---------------- AUTH ROUTES ----------------

@auth_router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest) -> LoginResponse:
    user = authenticate_user(payload.username, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    token = create_auth_token(user["id"])
    return LoginResponse(
        token=token,
        user={
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "role": user["role"],
        },
    )


@auth_router.get("/me")
def me(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return {"status": "ok", "user": current_user}


@auth_router.post("/logout", response_model=SimpleStatusResponse)
def logout(authorization: Optional[str] = Header(default=None)) -> SimpleStatusResponse:
    if authorization:
        parts = authorization.split(" ")
        if len(parts) == 2 and parts[0].lower() == "bearer":
            delete_auth_token(parts[1].strip())
    return SimpleStatusResponse(status="ok", message="Logged out successfully")


# ---------------- ADMIN USER MANAGEMENT ROUTES ----------------

@user_router.get("", response_model=List[UserResponse])
def get_all_users(_admin: Dict[str, Any] = Depends(require_admin)) -> List[UserResponse]:
    users = list_users()
    return [
        UserResponse(
            id=u["id"],
            username=u["username"],
            email=u.get("email") or "",
            role=u["role"],
            created_at=u.get("created_at") or "",
        )
        for u in users
    ]


@user_router.post("", response_model=UserResponse)
def create_new_user(
    payload: CreateUserRequest,
    _admin: Dict[str, Any] = Depends(require_admin),
) -> UserResponse:
    try:
        created = create_user(
            username=payload.username,
            password=payload.password,
            role=payload.role,
            email=payload.email or "",
        )
        return UserResponse(
            id=created["id"],
            username=created["username"],
            email=created["email"],
            role=created["role"],
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )


@user_router.delete("/{user_id}", response_model=SimpleStatusResponse)
def remove_user(
    user_id: str,
    _admin: Dict[str, Any] = Depends(require_admin),
) -> SimpleStatusResponse:
    try:
        success = delete_user(user_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
        return SimpleStatusResponse(status="ok", message="User deleted successfully")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
