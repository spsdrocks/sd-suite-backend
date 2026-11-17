from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from src.storage.postgres import get_db

router = APIRouter()

@router.get("/")
def read_root():
    return {"status": "healthy"}

@router.get("/db-health")
def check_db(db: Session = Depends(get_db)):
    result = db.execute(text("SELECT 1")).scalar()
    return {"database": "connected", "result": result}
