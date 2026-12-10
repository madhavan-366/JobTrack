"""Authentication identity verification endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.get("/me")
def read_authenticated_user(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict:
    """Return the verified user identity from the Supabase Bearer JWT."""
    return {
        "user_id": str(current_user.user_id),
        "email": current_user.email,
        "role": current_user.role,
    }
