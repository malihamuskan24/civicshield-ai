import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models import CitizenUser
from app.schemas.citizen import CitizenLogin, CitizenOut, CitizenRegister, CitizenToken

router = APIRouter(prefix="/citizens", tags=["citizens"])


@router.post("/register", response_model=CitizenOut, status_code=status.HTTP_201_CREATED)
def register_citizen(payload: CitizenRegister, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Valid email is required.")
    if len(payload.password) < 8:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Password must be at least 8 characters.")
    existing = db.scalar(select(CitizenUser).where(CitizenUser.email == email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    citizen = CitizenUser(
        id=uuid.uuid4(),
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(citizen)
    db.commit()
    db.refresh(citizen)
    return citizen


@router.post("/login", response_model=CitizenToken)
def login_citizen(payload: CitizenLogin, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    citizen = db.scalar(select(CitizenUser).where(CitizenUser.email == email))
    if citizen is None or not verify_password(payload.password, citizen.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )
    token = create_access_token(subject=citizen.email, extra_claims={"role": "citizen"})
    return CitizenToken(access_token=token)
