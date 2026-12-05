from flask import request
from flask.sessions import SecureCookieSessionInterface


class TransportAwareSession(SecureCookieSessionInterface):
    def get_cookie_secure(self, app):
        return request.is_secure or super().get_cookie_secure(app)
