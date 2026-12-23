from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.auth_utils import create_access_token, get_optional_user, safe_user_dict
from backend.core.db_manager import (
    authenticate_user,
    create_driver_signup,
    create_owner_signup,
    get_demo_user,
)


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)
    expected_role: Optional[str] = None


class DemoLoginRequest(BaseModel):
    mode: str = Field(..., pattern="^(owner|driver|driver_approved|driver_pending)$")


class OwnerSignupRequest(BaseModel):
    username: str = Field(..., min_length=2)
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=6)
    phone: str = Field(..., min_length=4)
    country: str = "India"
    state: str = "Karnataka"
    fleet_name: str = ""


class DriverSignupRequest(BaseModel):
    username: str = Field(..., min_length=2)
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=6)
    phone: str = Field(..., min_length=4)
    country: str = "India"
    state: str = "Karnataka"
    license_no: str = Field(..., min_length=3)
    license_type: str = Field("HMV", pattern="^(HMV|LMV)$")
    license_expiry: str
    experience_years: int = Field(3, ge=0, le=60)
    requested_vehicle_no: str = ""


@router.post("/login")
def login(payload: LoginRequest):
    user = authenticate_user(payload.identifier, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password.",
        )
    if payload.expected_role and user["role"] != payload.expected_role:
        other = "Driver Login" if user["role"] == "driver" else "Owner Login"
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This account belongs to a {user['role']} — please use the {other} tab.",
        )
    safe_u = safe_user_dict(user)
    return {"token": create_access_token(safe_u), "user": safe_u}


@router.post("/demo")
def demo_login(payload: DemoLoginRequest):
    user = get_demo_user(payload.mode)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo account unavailable.",
        )
    safe_u = safe_user_dict(user)
    return {"token": create_access_token(safe_u), "user": safe_u}


@router.post("/signup/owner")
def signup_owner(payload: OwnerSignupRequest):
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


@router.post("/signup/driver")
def signup_driver(payload: DriverSignupRequest):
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


@router.get("/me")
def get_me(user=Depends(get_optional_user)):
    return {"user": user}
