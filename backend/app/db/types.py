from datetime import datetime, timezone

from sqlalchemy import BigInteger, Integer


# BIGINT in MySQL, INTEGER in SQLite (needed for auto numbering in tests)
BigIntPK = BigInteger().with_variant(Integer, "sqlite")


def utcnow() -> datetime:
    """Current UTC time as a naive datetime (how we store every date)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)