"""Demo users so the app can be tried straight away. Synthetic data only."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import User, UserRole
from app.security import hash_password

DEMO_USERS = [
    ("Demo Policyholder", "policyholder@claimassist.test", UserRole.POLICYHOLDER),
    ("Demo Claims Handler", "handler@claimassist.test", UserRole.HANDLER),
    ("Demo Admin", "admin@claimassist.test", UserRole.ADMIN),
]


def ensure_demo_users(db: Session) -> None:
    for name, email, role in DEMO_USERS:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            db.add(User(name=name, email=email, role=role,
                        password_hash=hash_password(settings.demo_password)))
        elif user.password_hash is None:  # users created before sign-in existed
            user.password_hash = hash_password(settings.demo_password)
    db.commit()
