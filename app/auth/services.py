import json
from pathlib import Path

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash
import psycopg2
import re

from app.db import execute, query, transaction
from app.validation import text, ValidationError

# Equal-cost check even when the account file/username is absent.
_DUMMY_HASH = generate_password_hash('not-an-account')


def authenticate(username, password):
    try:
        record = json.loads(Path(current_app.config['ADMIN_FILE']).read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        record = {}
    valid = check_password_hash(record.get('password_hash', _DUMMY_HASH), password)
    return valid and username == record.get('username')


def authenticate_seller(email, password):
    row = query('SELECT seller_id,display_name,password_hash,is_active FROM seller WHERE email=%s',
                (email.strip().lower(),), one=True)
    valid = check_password_hash(row['password_hash'] if row else _DUMMY_HASH, password)
    return row if valid and row and row['is_active'] else None


def register_seller(data):
    name = text(data, 'display_name', '판매자명', 80)
    email = text(data, 'email', '이메일', 190).lower()
    if not re.fullmatch(r'[A-Za-z0-9.!#$%&\x27*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,63}', email):
        raise ValidationError('올바른 이메일 주소를 입력해 주세요.')
    password = data.get('password', '')
    if not 12 <= len(password) <= 128:
        raise ValidationError('비밀번호는 12~128자로 입력해 주세요.')
    if password != data.get('password_confirm'):
        raise ValidationError('비밀번호 확인이 일치하지 않습니다.')
    try:
        with transaction():
            owner, _ = execute('INSERT INTO seller (email,display_name,password_hash) VALUES (%s,%s,%s) RETURNING seller_id',
                               (email, name, generate_password_hash(password)))
    except psycopg2.errors.UniqueViolation as error:
        if error.diag.constraint_name == 'uq_seller_email':
            raise ValidationError('이미 가입된 이메일입니다. 로그인해 주세요.') from None
        raise
    return owner, name
