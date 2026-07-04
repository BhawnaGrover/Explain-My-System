from __future__ import annotations

from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from pydantic import BaseModel


class TokenPayload(BaseModel):
    sub: str
    role: str = "developer"


class JwtService:
    def __init__(self, secret: str, algorithm: str = "HS256", expire_minutes: int = 60) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._expire = expire_minutes

    def create_token(self, user_id: str, role: str = "developer") -> str:
        payload = {
            "sub": user_id,
            "role": role,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=self._expire),
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def decode_token(self, token: str) -> TokenPayload | None:
        try:
            data = jwt.decode(token, self._secret, algorithms=[self._algorithm])
            return TokenPayload(sub=data["sub"], role=data.get("role", "developer"))
        except JWTError:
            return None
