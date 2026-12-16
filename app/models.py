import datetime as dt

from sqlalchemy import Boolean, Column, DateTime, Integer, String

from app.database import Base


class User(Base):
    # Table ka naam "app_users" rakha hai taake purani "users" table se takraao na ho
    __tablename__ = "app_users"

    id = Column(Integer, primary_key=True)
    full_name = Column(String, nullable=False, default="")
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    business_name = Column(String, nullable=False, default="")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=dt.datetime.utcnow)