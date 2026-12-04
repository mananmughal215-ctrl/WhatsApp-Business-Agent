from pydantic import BaseModel, Field


# ---------- Auth ----------
class UserRegister(BaseModel):
    full_name: str
    email: str
    password: str
    business_name: str | None = None


class UserLogin(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    business_name: str | None = None

    class Config:
        from_attributes = True


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Products ----------
class ProductCreate(BaseModel):
    name: str
    description: str | None = None
    price: float
    stock: int = 0


class ProductOut(BaseModel):
    id: int
    name: str
    description: str | None = None
    price: float
    stock: int
    owner_id: int

    class Config:
        from_attributes = True


# ---------- WhatsApp ----------
class WhatsAppConnect(BaseModel):
    phone_number_id: str = Field(min_length=5, max_length=50)
    access_token: str = Field(min_length=10)