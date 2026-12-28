from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator


class Embedding(TypeDecorator):
    """A vector column: pgvector on PostgreSQL, a JSON list on SQLite.

    The same models and code run on both. On PostgreSQL the similarity search
    happens inside the database with pgvector's cosine distance operator (<=>).
    """

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from pgvector.sqlalchemy import Vector

            return dialect.type_descriptor(Vector())
        return dialect.type_descriptor(JSON())

    def process_result_value(self, value, dialect):
        if value is not None and dialect.name == "postgresql":
            return [float(x) for x in value]
        return value
