import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.router import router

# List of allowed origins for CORS.
CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

app = FastAPI()

# Add CORS middleware.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,  # Lets the browser send the auth cookies.
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the API router.
app.include_router(router)
