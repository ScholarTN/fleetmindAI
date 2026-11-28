from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)) -> User:
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"})
    user = await db.get(User, payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user


def require_roles(*roles: UserRole):
    """Allow the listed roles (admins are always allowed)."""
    allowed = {UserRole.ADMIN, *roles}

    async def check(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Your role ({user.role.value.replace('_', ' ')}) cannot perform this action.",
            )
        return user

    return check


# Role groups used across the API
FLEET_WRITE = require_roles(UserRole.FLEET_MANAGER)
DRIVER_WRITE = require_roles(UserRole.DRIVER_MANAGER, UserRole.FLEET_MANAGER)
DISPATCH_WRITE = require_roles(UserRole.DISPATCHER, UserRole.FLEET_MANAGER)
SAFETY_WRITE = require_roles(UserRole.SAFETY_MANAGER, UserRole.DISPATCHER, UserRole.FLEET_MANAGER)
ADMIN_ONLY = require_roles()
