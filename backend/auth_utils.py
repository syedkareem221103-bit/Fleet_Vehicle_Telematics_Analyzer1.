import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.core.db_manager import get_user_by_id


_SECRET_KEY = os.environ.get(
    "FLEET_OS_SECRET", "fleet-telematics-3d-spatial-command-os-key-2026"
).encode("utf-8")
_TOKEN_TTL_SEC = 60 * 60 * 24 * 7  # 7 days
_bearer_scheme = HTTPBearer(auto_error=False)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * ((4 - len(data) % 4) % 4)
    return base64.urlsafe_b64decode(data + pad)


def create_access_token(user: Dict[str, Any]) -> str:
    """Create a compact HMAC-SHA256 signed session token containing user id and role."""
    payload = {
        "uid": int(user["id"]),
        "role": str(user["role"]),
        "exp": int(time.time()) + _TOKEN_TTL_SEC,
    }
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(_SECRET_KEY, body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64url_encode(sig)}"


def verify_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify HMAC signature & expiry, returning token payload or None."""
    try:
        body, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(_SECRET_KEY, body.encode("ascii"), hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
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
    user = get_user_by_id(int(payload["uid"]))
    return safe_user_dict(user) if user else None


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
