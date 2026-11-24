from typing import Optional
from pydantic import BaseModel, Field

class UserProfileResponse(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    has_pin: bool

class PINVerifyRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=20)

class PINSetRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=20)
    current_pin: Optional[str] = None

class PINRecoverRequest(BaseModel):
    recovery_code: str = Field(..., min_length=4, max_length=50)
    new_pin: str = Field(..., min_length=4, max_length=20)
