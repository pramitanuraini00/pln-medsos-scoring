"""Token akses publik per unit. Database menyimpan hash, bukan token mentah."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import insert, select, update
from db.connection import get_engine
from db.queries import contributor_tokens, units


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token(unit_id, label, days=365):
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=int(days))
    with get_engine().begin() as c:
        c.execute(insert(contributor_tokens).values(token_hash=_hash(token), unit_id=unit_id,
                   label=label.strip() or "Pelapor umum", active=True, expires_at=expires))
    return token, expires


def resolve_token(token):
    if not token:
        return None
    with get_engine().connect() as c:
        row = c.execute(select(contributor_tokens, units.c.name.label("unit_name"))
                        .join(units, units.c.id == contributor_tokens.c.unit_id)
                        .where(contributor_tokens.c.token_hash == _hash(token),
                               contributor_tokens.c.active.is_(True))).mappings().first()
    if not row or (row["expires_at"] and row["expires_at"] < datetime.utcnow()):
        return None
    return {"unit_id": row["unit_id"], "unit_name": row["unit_name"], "label": row["label"]}


def list_tokens():
    from sqlalchemy import select
    import pandas as pd
    with get_engine().connect() as c:
        return pd.read_sql(select(contributor_tokens.c.id, contributor_tokens.c.unit_id,
                                  contributor_tokens.c.label, contributor_tokens.c.active,
                                  contributor_tokens.c.expires_at,
                                  units.c.name.label("unit")).join(units), c)


def revoke_token(token_id):
    with get_engine().begin() as c:
        c.execute(update(contributor_tokens).where(contributor_tokens.c.id == int(token_id)).values(active=False))
