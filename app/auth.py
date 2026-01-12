from passlib.context import CryptContext
from jose import jwt
import os
from datetime import datetime, timedelta

pwd = CryptContext(schemes=["bcrypt"])
SECRET = os.getenv("JWT_SECRET")

def hash_password(p):
    return pwd.hash(p)

def verify_password(p, h):
    return pwd.verify(p, h)

def create_access_token(data):
    payload = data.copy()
    payload["exp"] = datetime.utcnow() + timedelta(minutes=30)
    return jwt.encode(payload, SECRET, algorithm="HS256")
