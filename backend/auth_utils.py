from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.config import ACCESS_TOKEN_EXPIRE_MINUTES, JWT_ALGORITHM, JWT_SECRET
from backend.core.db_manager import get_user_by_id


_bearer_scheme = HTTPBearer(auto_error=False)


def create_access_token(user: Dict[str, Any]) -> str:
    """Create a short-lived HS256-signed JWT containing user id and role."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(int(user["id"])),
        "uid": int(user["id"]),
        "role": str(user["role"]),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token if isinstance(token, str) else token.decode("utf-8")


def verify_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and verify JWT with explicitly pinned algorithm and required claims."""
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub", "uid", "role"]},
        )
        return payload
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None


def safe_user_dict(user: Dict[str, Any]) -> Dict[str, Any]:
    """Strip password_hash before returning a user profile over HTTP."""
    return {k: v for k, v in user.items() if k != "password_hash"}


def get_optional_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> Optional[Dict[str, Any]]:
    if not creds or not creds.credentials:
        return None
    payload = verify_access_token(creds.credentials)
    if not payload:
        return None
    try:
        uid = int(payload["uid"])
    except (KeyError, TypeError, ValueError):
        return None
    user = get_user_by_id(uid)
    if not user or str(user.get("role")) != str(payload.get("role")):
        return None
    return safe_user_dict(user)


def get_current_user(
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in to access this terminal.",
        )
    return user


def require_owner(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user.get("role") != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner clearance required.",
        )
    return user


def require_driver(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user.get("role") != "driver":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver clearance required.",
        )
    return user
