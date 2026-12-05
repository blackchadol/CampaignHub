"""Explicit seller scoping; ownerless legacy data belongs to the existing admin."""
from flask import has_request_context, session


def seller_id():
    return session.get('seller_id') if has_request_context() else None


def scope(column='seller_id'):
    owner = seller_id()
    return (f'{column}=%s', [owner]) if owner is not None else ('1=1', [])
