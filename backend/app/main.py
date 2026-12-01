from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.health import router as health_router
from app.api.v1.messages import router as messages_router
from app.api.v1.users import router as users_router
from app.api.v1.ws import router as ws_router
from app.core.config import settings

# Create FastAPI application instance
app = FastAPI(title=settings.PROJECT_NAME)

# Allow cross-origin requests from the frontend during local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API route modules under /api/v1 prefix
app.include_router(health_router, prefix=settings.API_V1_PREFIX)
app.include_router(users_router, prefix=settings.API_V1_PREFIX)
app.include_router(messages_router, prefix=settings.API_V1_PREFIX)
app.include_router(ws_router, prefix=settings.API_V1_PREFIX)
