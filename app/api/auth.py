import os
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Depends, status, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, EmailStr, validator
from passlib.context import CryptContext
from jose import JWTError, jwt
from db import supabase

router = APIRouter(prefix="/auth", tags=["authentication"])

# Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "7d8e9f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 # 1 day for development
INSTITUTION_CODE = "GRIET@PARENTS"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# --- Models ---

class UserSignup(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3)
    password: str = Field(..., min_length=6)
    confirm_password: str
    institution_code: str

    @validator("confirm_password")
    def passwords_match(cls, v, values):
        if "password" in values and v != values["password"]:
            raise ValueError("passwords do not match")
        return v

    @validator("institution_code")
    def validate_code(cls, v):
        if v != INSTITUTION_CODE:
            raise ValueError(f"Invalid institution code. Access denied.")
        return v

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class GoogleLoginRequest(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None

# --- Utils ---

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(auth: HTTPAuthorizationCredentials = Security(security)):
    try:
        payload = jwt.decode(auth.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=401, detail="Invalid token")

        # Fetch user from Supabase
        r = supabase.table("users").select("*").eq("email", email).single().execute()
        if not r.data or r.data.get("is_active") is False:
            raise HTTPException(status_code=401, detail="User not found")
        return r.data
    except JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")

# --- Routes ---

@router.post("/signup")
def signup(data: UserSignup):
    # 1. Check if email exists
    check = supabase.table("users").select("id").eq("email", data.email).execute()
    if check.data:
        raise HTTPException(status_code=400, detail="Email already registered")

    # 2. Hash password and insert
    hashed = pwd_context.hash(data.password)
    user_dict = {
        "email": data.email,
        "username": data.username,
        "password_hash": hashed,
        "role": "admin", # Anyone with the code becomes admin
        "institution_code": data.institution_code,
        "is_active": True
    }

    try:
        res = supabase.table("users").insert(user_dict).execute()
        user_id = res.data[0]['id']

        # 3. Create empty profile
        supabase.table("user_profiles").insert({"id": user_id}).execute()

        return {"message": "Admin account created successfully", "email": data.email}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/login")
def login(data: UserLogin):
    # 1. Get user
    res = supabase.table("users").select("*").eq("email", data.email).single().execute()
    if not res.data:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    user = res.data

    # 2. Verify password
    if not user.get("password_hash") or not pwd_context.verify(data.password, user.get("password_hash")):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    # 3. Update login time
    supabase.table("users").update({"last_login": datetime.utcnow().isoformat()}).eq("id", user['id']).execute()

    # 4. Generate token
    if user.get("is_active") is False:
        raise HTTPException(403, "Account inactive")
    token = create_access_token(data={"sub": user["email"], "role": user["role"]})

    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user["role"],
        "username": user["username"]
    }

@router.get("/me")
def read_users_me(current_user: dict = Depends(get_current_user)):
    return {k: current_user.get(k) for k in ("id", "username", "role", "email", "school_id")}

@router.post("/google-login")
def google_login(data: GoogleLoginRequest):
    # 1. Check if user exists, if not, create them (role=admin for testing)
    res = supabase.table("users").select("*").eq("email", data.email).execute()

    if not res.data:
        # Create new user if not exists
        new_user = {
            "email": data.email,
            "username": data.full_name or data.email.split('@')[0],
            "role": "admin",
            "is_active": True,
            "institution_code": "GRIET@PARENTS"
        }
        res = supabase.table("users").insert(new_user).execute()
        user = res.data[0]
    else:
        user = res.data[0]

    # 2. Generate token
    if user.get("is_active") is False:
        raise HTTPException(403, "Account inactive")
    token = create_access_token(data={"sub": user["email"], "role": user["role"]})

    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user["role"],
        "username": user["username"]
    }
