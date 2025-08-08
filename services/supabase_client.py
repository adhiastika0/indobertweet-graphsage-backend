"""Supabase Client Setup

Provides a singleton-style Supabase client initialized from environment variables.

Environment variables required:
- SUPABASE_URL
- SUPABASE_ANON_KEY or SUPABASE_SERVICE_ROLE_KEY (prefer service role on server-side secure usage)

Usage:
from services.supabase_client import get_supabase
supabase = get_supabase()

Then call e.g. supabase.table("comments").select("*").execute()
"""
from functools import lru_cache
from typing import Optional
import os
from dotenv import load_dotenv

try:
    from supabase import create_client, Client
except ImportError:
    # Fallback stub to avoid runtime crash if dependency missing
    create_client = None  # type: ignore
    Client = None  # type: ignore

load_dotenv()

class SupabaseNotConfigured(Exception):
    pass

@lru_cache(maxsize=1)
def get_supabase() -> "Client":  # type: ignore
    """Return a cached Supabase client instance.
    Raises SupabaseNotConfigured if env vars missing or library not installed.
    """
    if create_client is None:
        raise SupabaseNotConfigured("Package 'supabase' belum terinstall. Tambahkan ke requirements.txt dan pip install.")

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")

    if not url or not key:
        raise SupabaseNotConfigured("Environment variables SUPABASE_URL dan SUPABASE_(SERVICE_ROLE_KEY|ANON_KEY) wajib diisi.")

    return create_client(url, key)

# Helper wrapper functions (optional)

def insert_row(table: str, data: dict):
    supabase = get_supabase()
    return supabase.table(table).insert(data).execute()

def upsert_row(table: str, data: dict, on_conflict: Optional[str] = None):
    supabase = get_supabase()
    q = supabase.table(table).upsert(data)
    if on_conflict:
        q = q.on_conflict(on_conflict)
    return q.execute()

def select_rows(table: str, columns: str = "*", **filters):
    supabase = get_supabase()
    query = supabase.table(table).select(columns)
    for k, v in filters.items():
        query = query.eq(k, v)
    return query.execute()

def delete_rows(table: str, **filters):
    supabase = get_supabase()
    query = supabase.table(table).delete()
    for k, v in filters.items():
        query = query.eq(k, v)
    return query.execute()
