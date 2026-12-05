from collections import defaultdict, deque
from functools import wraps
import time

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.db import query
from app.validation import ValidationError

from .services import authenticate, authenticate_seller, register_seller

bp = Blueprint('auth', __name__)
_attempts = defaultdict(deque)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('admin'):
            return redirect(url_for('auth.login'))
        if session.get('seller_id') is not None:
            owner = query('SELECT is_active FROM seller WHERE seller_id=%s', (session['seller_id'],), one=True)
            if not owner or not owner['is_active']:
                session.clear()
                return redirect(url_for('auth.login'))
        return view(*args, **kwargs)
    return wrapped


@bp.route('/admin/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        now = time.monotonic()
        attempts = _attempts[request.remote_addr]
        while attempts and now - attempts[0] > 300:
            attempts.popleft()
        if len(attempts) >= 5:
            flash('로그인 시도가 많습니다. 5분 뒤 다시 시도해 주세요.', 'error')
            return render_template('auth/login.html'), 429
        attempts.append(now)
        if authenticate(request.form.get('username', ''), request.form.get('password', '')):
            attempts.clear()
            session.clear()
            session['admin'] = True
            session['role'] = 'admin'
            session['display_name'] = '관리자'
            session.permanent = True
            return redirect(url_for('dashboard.index'))
        seller = authenticate_seller(request.form.get('username', ''), request.form.get('password', ''))
        if seller:
            attempts.clear()
            session.clear()
            session.update(admin=True, role='seller', seller_id=seller['seller_id'], display_name=seller['display_name'])
            session.permanent = True
            return redirect(url_for('dashboard.index'))
        flash('아이디 또는 비밀번호를 확인해 주세요.', 'error')
        return render_template('auth/login.html'), 401
    return render_template('auth/login.html')


@bp.route('/seller/signup', methods=['GET', 'POST'])
def signup():
    if session.get('admin'):
        return redirect(url_for('dashboard.index'))
    if request.method == 'POST':
        now = time.monotonic()
        attempts = _attempts['signup:' + str(request.remote_addr)]
        while attempts and now - attempts[0] > 300:
            attempts.popleft()
        if len(attempts) >= 10:
            flash('가입 요청이 많습니다. 잠시 후 다시 시도해 주세요.', 'error')
            return render_template('auth/signup.html'), 429
        attempts.append(now)
        try:
            owner, name = register_seller(request.form)
            session.clear()
            session.update(admin=True, role='seller', seller_id=owner, display_name=name)
            session.permanent = True
            flash('가입이 완료되었습니다. 첫 상품을 등록해 보세요.', 'success')
            return redirect(url_for('dashboard.index'))
        except ValidationError as error:
            flash(str(error), 'error')
            return render_template('auth/signup.html'), 400
    return render_template('auth/signup.html')


@bp.post('/admin/logout')
@login_required
def logout():
    session.clear()
    return redirect(url_for('auth.login'))
