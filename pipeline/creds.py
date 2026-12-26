"""Credential lookup: environment first, then a local file (never committed)."""
import os

def cred(env_name, fallback_path=None):
    v = os.environ.get(env_name)
    if v and v.strip():
        return v.strip()
    if fallback_path and os.path.exists(fallback_path):
        return open(fallback_path).read().strip()
    raise SystemExit('missing credential: set %s (or provide %s)' % (env_name, fallback_path))
