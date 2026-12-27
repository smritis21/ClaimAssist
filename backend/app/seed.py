"""Demo users so the app can be tried straight away. Synthetic data only."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserRole

DEMO_USERS = [
    ("Demo Policyholder", "policyholder@claimassist.test", UserRole.POLICYHOLDER),
    ("Demo Claims Handler", "handler@claimassist.test", UserRole.HANDLER),
    ("Demo Admin", "admin@claimassist.test", UserRole.ADMIN),
]


def ensure_demo_users(db: Session) -> None:
    for name, email, role in DEMO_USERS:
        if not db.scalar(select(User).where(User.email == email)):
            db.add(User(name=name, email=email, role=role))
    db.commit()
