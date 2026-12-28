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


def ensure_policies(db) -> None:
    """Index the demo policies in data/policies on first start (or when the embedder changed)."""
    from sqlalchemy import select

    from app.config import settings
    from app.models import PolicyChunk
    from app.rag.embeddings import get_embedder
    from app.rag.policies import index_folder

    if not settings.auto_index_policies or not settings.policies_dir.exists():
        return
    embedder = get_embedder()
    if db.scalar(select(PolicyChunk).where(PolicyChunk.embedding_model == embedder.name).limit(1)):
        return
    index_folder(db, embedder, settings.policies_dir)
    db.commit()
