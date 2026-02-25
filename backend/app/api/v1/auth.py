"""Authentication API routes."""
from fastapi import APIRouter, HTTPException, status

from app.core.auth import create_access_token, verify_credentials
from app.schemas.auth import LoginRequest, LoginResponse, LogoutResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest) -> LoginResponse:
    """Authenticate user and return JWT token."""
    if not verify_credentials(request.username, request.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = create_access_token(data={"sub": request.username})
    return LoginResponse(access_token=access_token, token_type="bearer")


@router.post("/logout", response_model=LogoutResponse)
async def logout() -> LogoutResponse:
    """Logout user (client should discard token)."""
    return LogoutResponse(message="Logged out")
