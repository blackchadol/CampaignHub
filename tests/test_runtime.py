"""Security and WSGI checks that do not require a database connection."""
import secrets
import unittest
from unittest.mock import patch

from flask import request
import psycopg2

from app import create_app


class RuntimeTests(unittest.TestCase):
    def application(self, **overrides):
        return create_app({'TESTING': True, 'SECRET_KEY': secrets.token_urlsafe(32),
                           'TRUST_PROXY': False, 'TRUSTED_HOSTS': None, **overrides})

    def test_wsgi_import_and_startup_never_connect_to_database(self):
        with patch('psycopg2.connect', side_effect=AssertionError('startup connected to DB')):
            app = self.application()
            response = app.test_client().get('/')
            self.assertEqual(response.status_code, 200)

    def test_database_errors_do_not_expose_details(self):
        app = self.application()
        marker = 'private-password-and-customer-data'
        with patch('app.orders.services.query', side_effect=psycopg2.OperationalError(marker)):
            with self.assertLogs(app.logger, level='ERROR') as log:
                response = app.test_client().get('/buy/example')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(marker, response.text)
        self.assertNotIn(marker, '\n'.join(log.output))

    def test_proxy_headers_are_only_trusted_when_enabled(self):
        for enabled in (False, True):
            app = self.application(TRUST_PROXY=enabled)

            @app.get('/transport-test')
            def transport():
                return {'secure': request.is_secure, 'remote': request.remote_addr}

            result = app.test_client().get('/transport-test', headers={
                'X-Forwarded-Proto': 'https', 'X-Forwarded-For': '192.0.2.25',
            }).json
            self.assertEqual(result['secure'], enabled)
            self.assertEqual(result['remote'], '192.0.2.25' if enabled else '127.0.0.1')

    def test_unrecognized_host_is_rejected(self):
        app = self.application(TRUSTED_HOSTS=['campaignhub.example.com'])
        self.assertEqual(app.test_client().get('/', base_url='https://untrusted.invalid').status_code, 400)


if __name__ == '__main__':
    unittest.main()
