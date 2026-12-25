from typing import Annotated

from fastapi import APIRouter, Depends
from psycopg import Connection
from sqlalchemy import text

from src.api.auth.router import router as auth_router
from src.api.oidc.router import router as oidc_router
from src.storage.postgres import get_db

router = APIRouter()
router.include_router(auth_router)
router.include_router(oidc_router)

PGConn = Annotated[Connection, Depends(get_db)]


@router.get("/")
def read_root():
    return {"status": "healthy"}


@router.get("/db-health")
def check_db(db: PGConn):
    result = db.execute(text("SELECT 1")).scalar()
    return {"database": "connected", "result": result}
