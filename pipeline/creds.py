"""Credential lookup: environment first, then files in SH8LNA_SECRETS_DIR."""
import os

SECRETS_DIR = os.environ.get('SH8LNA_SECRETS_DIR', '').strip()
PRIVATE_PATHS = {
    name: os.path.join(SECRETS_DIR, filename) if SECRETS_DIR else None
    for name, filename in {
        'SUPABASE_SERVICE_KEY': 'supabase_service_key.txt',
        'GITHUB_TOKEN': 'github_token.txt',
        'SUPABASE_ACCESS_TOKEN': 'supabase_access_token.txt',
    }.items()
}

def cred(env_name, fallback_path=None):
    value = os.environ.get(env_name)
    if value and value.strip():
        return value.strip()
    for path in (PRIVATE_PATHS.get(env_name), fallback_path):
        if path and os.path.exists(path):
            with open(path, encoding='utf-8') as handle:
                value = handle.read().strip()
            if value:
                return value
    raise SystemExit('missing credential: set %s or provide its private workspace file' % env_name)
