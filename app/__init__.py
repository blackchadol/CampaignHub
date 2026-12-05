import logging

from flask import Flask, render_template, request, url_for
from pathlib import Path
from flask_wtf.csrf import CSRFProtect, CSRFError
import psycopg2
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import configuration
from .db import close_db
from .sessions import TransportAwareSession


def create_app(overrides=None):
    app = Flask(__name__)
    app.session_interface = TransportAwareSession()
    app.config.update(configuration())
    if overrides:
        app.config.update(overrides)
    if not app.config['SECRET_KEY']:
        raise RuntimeError('SECRET_KEY is missing. Configure the environment or local .env.')
    if app.config['TRUST_PROXY']:
        # Enable only behind the single loopback Nginx proxy in deployment/.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    CSRFProtect(app)
    app.teardown_appcontext(close_db)

    @app.context_processor
    def page_links():
        def page_url(page):
            parameters = request.args.to_dict()
            parameters['page'] = page
            return url_for(request.endpoint, **(request.view_args or {}), **parameters)
        def buy_url(code):
            base = app.config.get('PUBLIC_BASE_URL')
            runtime = Path(app.root_path).parent / '.local' / 'public-url.txt'
            if not base and runtime.exists():
                base = runtime.read_text(encoding='utf-8').strip()
            return base.rstrip('/') + url_for('orders.buy',code=code) if base else url_for('orders.buy',code=code,_external=True)
        return {'page_url': page_url, 'buy_url':buy_url}
    from .auth.routes import bp as auth
    from .dashboard.routes import bp as dashboard
    from .catalog.routes import bp as catalog
    from .operations.routes import bp as operations
    from .orders.routes import bp as orders
    from .analytics.routes import bp as analytics
    for blueprint in (auth, dashboard, catalog, operations, orders, analytics):
        app.register_blueprint(blueprint)

    @app.template_filter('won')
    def won(value):
        return f'{value or 0:,.0f}'

    @app.template_filter('masked_phone')
    def masked_phone(value):
        return (value[:3] + '****' + value[-4:]) if value and len(value) >= 9 else '—'

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['X-CampaignHub-Version'] = 'seller-media-v2'
        if request.path.startswith(('/admin','/receipt','/buy','/seller')):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.errorhandler(psycopg2.Error)
    def database_error(error):
        app.logger.error('Database request failed; SQLSTATE=%s', error.pgcode or 'connection')
        return render_template('error.html', message='데이터베이스 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.'), 503

    @app.errorhandler(CSRFError)
    def csrf_error(_error):
        return render_template('error.html', message='입력 화면이 만료되었습니다. 페이지를 새로 열고 다시 시도해 주세요.'), 400

    @app.errorhandler(404)
    def not_found(_error):
        return render_template('error.html', message='요청한 페이지나 데이터가 없습니다.',isolated=request.path.startswith('/buy/')), 404

    @app.errorhandler(413)
    def too_large(_error):
        return render_template('error.html',message='파일 크기가 너무 큽니다. 각 이미지 8MB, 전체 요청 18MB 이하로 등록해 주세요.'),413

    @app.errorhandler(500)
    def server_error(_error):
        return render_template('error.html', message='요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.'), 500

    return app
