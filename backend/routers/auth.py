import re
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator

from backend.auth_utils import create_access_token, get_current_user, get_optional_user, safe_user_dict
from backend.config import DEMO_MODE, IS_PRODUCTION
from backend.core.db_manager import (
    authenticate_user,
    create_driver_signup,
    create_owner_signup,
    get_demo_user,
    update_user_profile,
)
from backend.limiter import limiter


router = APIRouter(prefix="/api/auth", tags=["Authentication"])

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{2,50}$")


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)
    expected_role: Optional[Literal["owner", "driver"]] = None


class DemoLoginRequest(BaseModel):
    mode: Literal["owner", "driver", "driver_approved", "driver_pending"]


class OwnerSignupRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    phone: str = Field(..., min_length=4, max_length=25)
    country: str = Field("India", min_length=2, max_length=60)
    state: str = Field("Karnataka", min_length=2, max_length=60)
    fleet_name: str = Field("", max_length=80)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        clean = v.strip()
        if not _USERNAME_RE.match(clean):
            raise ValueError("Username may only contain letters, digits, '.', '_', or '-' (2-50 chars).")
        return clean

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        clean = v.strip()
        if not _EMAIL_RE.match(clean):
            raise ValueError("Please enter a valid email address.")
        return clean


class DriverSignupRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    phone: str = Field(..., min_length=4, max_length=25)
    country: str = Field("India", min_length=2, max_length=60)
    state: str = Field("Karnataka", min_length=2, max_length=60)
    license_no: str = Field(..., min_length=3, max_length=40)
    license_type: Literal["HMV", "LMV"] = "HMV"
    license_expiry: str = Field(..., min_length=8, max_length=20)
    experience_years: int = Field(3, ge=0, le=60)
    requested_vehicle_no: str = Field("", max_length=40)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        clean = v.strip()
        if not _USERNAME_RE.match(clean):
            raise ValueError("Username may only contain letters, digits, '.', '_', or '-' (2-50 chars).")
        return clean

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        clean = v.strip()
        if not _EMAIL_RE.match(clean):
            raise ValueError("Please enter a valid email address.")
        return clean

    @field_validator("license_expiry")
    @classmethod
    def check_expiry_date(cls, v: str) -> str:
        clean = v.strip()
        try:
            datetime.strptime(clean, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("License expiry must use YYYY-MM-DD format.") from exc
        return clean


class ProfileUpdateRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    email: str = Field(..., min_length=5, max_length=120)
    phone: str = Field(..., min_length=4, max_length=25)
    country: str = Field("India", min_length=2, max_length=60)
    state: str = Field("Karnataka", min_length=2, max_length=60)
    fleet_name: Optional[str] = Field(None, max_length=80)
    license_no: Optional[str] = Field(None, max_length=40)
    license_type: Optional[Literal["HMV", "LMV"]] = None
    license_expiry: Optional[str] = Field(None, max_length=20)
    experience_years: Optional[int] = Field(None, ge=0, le=60)
    requested_vehicle_no: Optional[str] = Field(None, max_length=40)
    current_password: Optional[str] = Field(None, max_length=128)
    new_password: Optional[str] = Field(None, max_length=128)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        clean = v.strip()
        if not _USERNAME_RE.match(clean):
            raise ValueError("Username may only contain letters, digits, '.', '_', or '-' (2-50 chars).")
        return clean

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        clean = v.strip()
        if not _EMAIL_RE.match(clean):
            raise ValueError("Please enter a valid email address.")
        return clean

    @field_validator("license_expiry")
    @classmethod
    def check_optional_expiry(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        clean = v.strip()
        try:
            datetime.strptime(clean, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("License expiry must use YYYY-MM-DD format.") from exc
        return clean

    @field_validator("new_password")
    @classmethod
    def check_optional_new_password(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        if len(v) < 6:
            raise ValueError("New password must be at least 6 characters long.")
        return v


class SafeUserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: str
    phone: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    license_no: Optional[str] = None
    license_type: Optional[str] = None
    license_expiry: Optional[str] = None
    experience_years: Optional[int] = 0
    safety_score: Optional[float] = 90.0
    approval_status: str
    assigned_vehicle_id: Optional[int] = None
    requested_vehicle_no: Optional[str] = ""
    created_at: Optional[str] = None


class AuthTokenResponse(BaseModel):
    token: str
    user: SafeUserResponse


class SignupResponse(BaseModel):
    user: SafeUserResponse


class MeResponse(BaseModel):
    user: Optional[SafeUserResponse] = None


class AuthConfigResponse(BaseModel):
    demo_mode: bool
    env: str


@router.get("/config", response_model=AuthConfigResponse)
def get_auth_config():
    return {
        "demo_mode": DEMO_MODE,
        "env": "production" if IS_PRODUCTION else "development",
    }


@router.post("/login", response_model=AuthTokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest):
    user = authenticate_user(payload.identifier, payload.password)
    if not user or (payload.expected_role and user["role"] != payload.expected_role):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password.",
        )
    safe_u = safe_user_dict(user)
    return {"token": create_access_token(safe_u), "user": safe_u}


@router.post("/demo", response_model=AuthTokenResponse)
@limiter.limit("15/minute")
def demo_login(request: Request, payload: DemoLoginRequest):
    if not DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo login is disabled in this environment.",
        )
    user = get_demo_user(payload.mode)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo account unavailable.",
        )
    safe_u = safe_user_dict(user)
    return {"token": create_access_token(safe_u), "user": safe_u}


@router.post("/signup/owner", response_model=SignupResponse)
@limiter.limit("5/minute")
def signup_owner(request: Request, payload: OwnerSignupRequest):
    try:
        user = create_owner_signup(
            username=payload.username,
            email=payload.email,
            password=payload.password,
            phone=payload.phone,
            country=payload.country,
            state=payload.state,
            fleet_name=payload.fleet_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"user": safe_user_dict(user)}


@router.post("/signup/driver", response_model=SignupResponse)
@limiter.limit("5/minute")
def signup_driver(request: Request, payload: DriverSignupRequest):
    try:
        user = create_driver_signup(
            username=payload.username,
            email=payload.email,
            password=payload.password,
            phone=payload.phone,
            country=payload.country,
            state=payload.state,
            license_no=payload.license_no,
            license_type=payload.license_type,
            license_expiry=payload.license_expiry,
            experience_years=payload.experience_years,
            requested_vehicle_no=payload.requested_vehicle_no,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"user": safe_user_dict(user)}


@router.get("/me", response_model=MeResponse)
def get_me(user=Depends(get_optional_user)):
    return {"user": user}


@router.put("/profile", response_model=SignupResponse)
@limiter.limit("15/minute")
def update_my_profile(
    request: Request,
    payload: ProfileUpdateRequest,
    user=Depends(get_current_user),
):
    try:
        updated = update_user_profile(
            user_id=int(user["id"]),
            username=payload.username,
            email=payload.email,
            phone=payload.phone,
            country=payload.country,
            state=payload.state,
            fleet_name=payload.fleet_name,
            license_no=payload.license_no,
            license_type=payload.license_type,
            license_expiry=payload.license_expiry,
            experience_years=payload.experience_years,
            requested_vehicle_no=payload.requested_vehicle_no,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return {"user": safe_user_dict(updated)}
