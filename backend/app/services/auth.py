from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache
from app.core.config import settings
from app.core.exceptions import ConflictError, DomainError
from app.core.security import create_access_token, create_refresh_token, decode_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories import UserRepository
from app.schemas.auth import TokenResponse, UserOut, UserRegister


class AuthError(DomainError):
    status_code = 401


class TooManyAttempts(DomainError):
    status_code = 429


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.repo = UserRepository(db)

    async def register(self, payload: UserRegister) -> User:
        if await self.repo.get_by(email=payload.email.lower()):
            raise ConflictError("Email already registered.")
        # Self-service sign-up can never grant admin — except for the very
        # first account, which bootstraps a fresh installation.
        role = payload.role
        if role == UserRole.ADMIN and await self.repo.count() > 0:
            role = UserRole.DISPATCHER
        user = User(
            email=payload.email.lower(),
            full_name=payload.full_name.strip(),
            hashed_password=hash_password(payload.password),
            role=role,
        )
        return await self.repo.create(user)

    async def authenticate(self, email: str, password: str) -> User:
        key = f"login-fail:{email.lower()}"
        failures = await cache.get(key) or 0
        if failures >= settings.LOGIN_MAX_ATTEMPTS:
            raise TooManyAttempts("Too many failed sign-in attempts. Try again in a few minutes.")
        user = await self.repo.get_by(email=email.lower())
        if not user or not verify_password(password, user.hashed_password):
            await cache.set(key, failures + 1, ttl=settings.LOGIN_WINDOW_SECONDS)
            raise AuthError("Invalid email or password.")
        await cache.invalidate(key)
        if not user.is_active:
            raise DomainError("Account is deactivated.")
        user.last_login = datetime.now(UTC)
        return user

    @staticmethod
    def issue_tokens(user: User) -> TokenResponse:
        return TokenResponse(
            access_token=create_access_token(user.id),
            refresh_token=create_refresh_token(user.id),
            user=UserOut.model_validate(user),
        )

    async def refresh(self, refresh_token: str) -> TokenResponse:
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise AuthError("Invalid or expired refresh token.")
        user = await self.repo.get(payload["sub"])
        if not user or not user.is_active:
            raise AuthError("User not found.")
        return self.issue_tokens(user)
