"""
Auth endpoints: register, login, me.
These routes are public — no JWT dependency.
"""
from fastapi import APIRouter, HTTPException, status, Depends

from app.auth.models import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.auth.utils import (
    create_access_token,
    create_user,
    delete_user,
    get_current_user,
    get_user_by_email,
    get_user_by_username,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest):
    """Create a new account and return an access token."""
    if get_user_by_username(req.username):
        raise HTTPException(status_code=400, detail="Username already taken")
    if req.email and get_user_by_email(req.email):
        raise HTTPException(status_code=400, detail="Email already registered")
    user = create_user(req.username, req.email, req.password, req.phone_number)
    token = create_access_token(user["username"])
    return TokenResponse(access_token=token, user=UserResponse(**user))


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest):
    """Authenticate with username + password and return an access token."""
    user = get_user_by_username(req.username)
    if not user or not verify_password(req.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    token = create_access_token(user["username"])
    return TokenResponse(access_token=token, user=UserResponse(**user))


@router.get("/me", response_model=UserResponse)
def me(current_user: dict = Depends(get_current_user)):
    """Return the currently authenticated user's profile."""
    return UserResponse(**current_user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(current_user: dict = Depends(get_current_user)):
    """Delete the currently authenticated user's account."""
    deleted = delete_user(current_user["id"], current_user["username"])
    if not deleted:
        raise HTTPException(status_code=404, detail="User not found")
    return None
