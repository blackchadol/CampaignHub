import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def configuration():
    if os.getenv('LOAD_DOTENV', '1') == '1':
        load_dotenv(ROOT / '.env', override=False)
    return {
        'SECRET_KEY': os.getenv('SECRET_KEY'),
        'DB_HOST': os.getenv('DB_HOST', '127.0.0.1'),
        'DB_PORT': int(os.getenv('DB_PORT', '5432')),
        'DB_NAME': os.getenv('DB_NAME', 'campaignhub'),
        'DB_USER': os.getenv('DB_USER', 'campaign_app'),
        'DB_PASSWORD': os.getenv('DB_PASSWORD', ''),
        'ADMIN_FILE': os.getenv('ADMIN_FILE', str(ROOT / '.local' / 'admin.json')),
        'UPLOAD_FOLDER': os.getenv('UPLOAD_FOLDER', str(ROOT / 'app' / 'static' / 'uploads')),
        'TRUST_PROXY': os.getenv('TRUST_PROXY', '0') == '1',
        'TRUSTED_HOSTS': [h.strip() for h in os.getenv('TRUSTED_HOSTS', '').split(',') if h.strip()] or None,
        'PUBLIC_BASE_URL': os.getenv('PUBLIC_BASE_URL', '').rstrip('/'),
        'SESSION_COOKIE_HTTPONLY': True,
        'SESSION_COOKIE_SAMESITE': 'Lax',
        'SESSION_COOKIE_SECURE': os.getenv('COOKIE_SECURE', '0') == '1',
        'PERMANENT_SESSION_LIFETIME': timedelta(hours=8),
        'MAX_CONTENT_LENGTH': 18 * 1024 * 1024,
        'WTF_CSRF_TIME_LIMIT': 8 * 60 * 60,
    }
