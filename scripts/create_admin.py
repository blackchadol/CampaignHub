"""Create/update the single local administrator using a password hash."""
import argparse
from getpass import getpass
import json
from pathlib import Path
import secrets

from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--generate', action='store_true', help='Save initial login to ignored .local/admin-login.txt')
parser.add_argument('--username', default='admin')
args = parser.parse_args()
if not args.username.strip() or len(args.username) > 50:
    raise SystemExit('Username must have 1-50 characters.')
password = secrets.token_urlsafe(18) if args.generate else getpass('New admin password (12+ characters): ')
if len(password) < 12:
    raise SystemExit('Use at least 12 characters.')
directory = ROOT / '.local'
directory.mkdir(exist_ok=True)
if args.generate and (directory / 'admin.json').exists():
    raise SystemExit('Admin already exists. Omit --generate to change the password interactively.')
(directory / 'admin.json').write_text(json.dumps({
    'username': args.username.strip(), 'password_hash': generate_password_hash(password),
}), encoding='utf-8')
if args.generate:
    (directory / 'admin-login.txt').write_text(
        f'URL: http://127.0.0.1:5000/admin/login\nUsername: {args.username}\nPassword: {password}\n', encoding='utf-8')
    print('Initial login saved to .local/admin-login.txt (not tracked by Git).')
else:
    initial = directory / 'admin-login.txt'
    if initial.exists():
        initial.unlink()
    print('Admin password hash updated.')
