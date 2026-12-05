from contextlib import contextmanager
from uuid import uuid4

from flask import current_app, g
import psycopg2
from psycopg2.extras import RealDictCursor


def get_db():
    if 'db' not in g:
        cfg = current_app.config
        g.db = psycopg2.connect(
            host=cfg['DB_HOST'], port=cfg['DB_PORT'], dbname=cfg['DB_NAME'],
            user=cfg['DB_USER'], password=cfg['DB_PASSWORD'],
            connect_timeout=5, cursor_factory=RealDictCursor,
            options='-c search_path=pg_catalog,campaign,pg_temp -c timezone=Asia/Seoul '
                    '-c statement_timeout=10000 -c lock_timeout=5000 '
                    '-c idle_in_transaction_session_timeout=30000',
            application_name='campaignhub',
        )
        g.db.set_client_encoding('UTF8')
        g.db.autocommit = True
    return g.db


def query(sql, args=None, one=False):
    with get_db().cursor() as cursor:
        cursor.execute(sql, args)
        return cursor.fetchone() if one else cursor.fetchall()


def execute(sql, args=None):
    with get_db().cursor() as cursor:
        cursor.execute(sql, args)
        count = cursor.rowcount
        row = cursor.fetchone() if cursor.description else None
        return (next(iter(row.values())) if row else None), count


@contextmanager
def transaction():
    connection = get_db()
    if not connection.autocommit:
        savepoint = 'sp_' + uuid4().hex
        with connection.cursor() as cursor:
            cursor.execute('SAVEPOINT ' + savepoint)
            try:
                yield connection
            except BaseException:
                cursor.execute('ROLLBACK TO SAVEPOINT ' + savepoint)
                raise
            finally:
                cursor.execute('RELEASE SAVEPOINT ' + savepoint)
        return
    connection.autocommit = False
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.autocommit = True


def close_db(_error=None):
    connection = g.pop('db', None)
    if connection is not None:
        connection.close()
