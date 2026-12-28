"""Make the audit log append-only at the database layer (US-11: entries can't be edited or deleted)."""
from sqlalchemy import event

from app.models.audit import AuditLog


class AuditLogImmutableError(Exception):
    pass


@event.listens_for(AuditLog, "before_update")
def _block_update(mapper, connection, target):
    raise AuditLogImmutableError("Audit log entries cannot be changed")


@event.listens_for(AuditLog, "before_delete")
def _block_delete(mapper, connection, target):
    raise AuditLogImmutableError("Audit log entries cannot be deleted")
