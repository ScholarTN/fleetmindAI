from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import ADMIN_ONLY, get_current_user
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.models.user import User
from app.repositories import UserRepository
from app.schemas.auth import RefreshRequest, TokenResponse, UserAdminUpdate, UserLogin, UserOut, UserRegister
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/users", tags=["Users"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)):
    return await AuthService(db).register(payload)


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    return service.issue_tokens(await service.authenticate(payload.email, payload.password))


@router.post("/token", include_in_schema=True, summary="OAuth2 password flow (Swagger 'Authorize')")
async def token(form: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    user = await AuthService(db).authenticate(form.username, form.password)
    return {"access_token": AuthService.issue_tokens(user).access_token, "token_type": "bearer"}


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    return await AuthService(db).refresh(payload.refresh_token)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user


@users_router.get("", response_model=list[UserOut], dependencies=[Depends(ADMIN_ONLY)])
async def list_users(db: AsyncSession = Depends(get_db)):
    return await UserRepository(db).list(limit=500)


@users_router.patch("/{user_id}", response_model=UserOut, dependencies=[Depends(ADMIN_ONLY)])
async def update_user(user_id: str, payload: UserAdminUpdate, db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    user = await repo.get(user_id)
    if not user:
        raise NotFoundError("User not found.")
    return await repo.update(user, payload.model_dump(exclude_unset=True))
