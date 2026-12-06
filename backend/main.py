from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr
from sqlalchemy import ForeignKey, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

# ===== CONFIGURATION: adjust settings here =====
SECRET_KEY = "local-learning-secret-change-before-deployment"
ALGORITHM = "HS256"
TOKEN_MINUTES = 60
DATABASE_URL = "sqlite:///./app.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
password_hash = PasswordHash.recommended()
bearer = HTTPBearer()


# ===== DATABASE TABLES =====
class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String)
    equipment: Mapped[list["Equipment"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class Equipment(Base):
    __tablename__ = "equipment"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(String, default="")
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    owner: Mapped[User] = relationship(back_populates="equipment")


Base.metadata.create_all(engine)


# ===== PYDANTIC INPUT / OUTPUT VALIDATION =====
class RegisterInput(BaseModel):
    email: EmailStr
    password: str


class LoginInput(BaseModel):
    email: EmailStr
    password: str


class EquipmentInput(BaseModel):
    name: str
    description: str = ""


class EquipmentOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str


# ===== FASTAPI APP + REUSABLE HELPERS (boilerplate) =====
app = FastAPI(title="My Equipment API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Local learning only; restrict before deployment.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db=Depends(get_db),
) -> User:
    try:
        payload = jwt.decode(
            credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM]
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User no longer exists")
    return user


def create_access_token(user: User) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode(
        {"sub": str(user.id), "exp": expires},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


# ===== API ENDPOINTS: the app's features =====
@app.post("/auth/register", status_code=201)
def register(data: RegisterInput, db=Depends(get_db)):
    if len(data.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    if db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(status_code=409, detail="Email is already registered")

    user = User(email=data.email, password_hash=password_hash.hash(data.password))
    db.add(user)
    db.commit()
    return {"message": "Account created. You can now log in."}


@app.post("/auth/login")
def login(data: LoginInput, db=Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not password_hash.verify(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    return {"access_token": create_access_token(user), "token_type": "bearer"}


@app.get("/equipment", response_model=list[EquipmentOutput])
def list_equipment(user: User = Depends(current_user), db=Depends(get_db)):
    # Only return rows owned by the authenticated user.
    return db.scalars(
        select(Equipment).where(Equipment.owner_id == user.id).order_by(Equipment.id)
    ).all()


@app.post("/equipment", response_model=EquipmentOutput, status_code=201)
def add_equipment(
    data: EquipmentInput,
    user: User = Depends(current_user),
    db=Depends(get_db),
):
    name = data.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Equipment name is required")

    item = Equipment(
        name=name,
        description=data.description.strip(),
        owner_id=user.id,  # Never accept owner_id from the frontend.
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.delete("/equipment/{equipment_id}")
def delete_equipment(
    equipment_id: int,
    user: User = Depends(current_user),
    db=Depends(get_db),
):
    # Both the item ID and authenticated owner must match.
    item = db.scalar(
        select(Equipment).where(
            Equipment.id == equipment_id,
            Equipment.owner_id == user.id,
        )
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Equipment not found")

    db.delete(item)
    db.commit()
    return {"message": "Equipment deleted"}
