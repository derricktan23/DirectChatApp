from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


# Request body for creating a new user
class UserCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    display_name: str = Field(..., min_length=1, max_length=100)


# Request body for username-only login
class UserLogin(BaseModel):
    username: str = Field(..., min_length=1)


# Response schema returned to the client
class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    created_at: datetime
