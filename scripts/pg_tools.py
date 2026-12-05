"""Explicit administrator tools. Never import this from the web application."""
import os
from pathlib import Path

import psycopg2
from psycopg2 import sql

ROOT = Path(__file__).resolve().parents[1]


def admin_connection():
    # libpq PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSFILE, independently of app DB_*.
    if not os.getenv('PGDATABASE') or not os.getenv('PGUSER'):
        raise RuntimeError('Set PGDATABASE and PGUSER explicitly for the migration administrator.')
    connection = psycopg2.connect(connect_timeout=5, application_name='campaignhub-migration')
    connection.set_client_encoding('UTF8')
    return connection


def as_owner(cursor):
    cursor.execute(sql.SQL('SET LOCAL ROLE {}').format(sql.Identifier('campaign_owner')))
    cursor.execute("SET LOCAL search_path=campaign,pg_catalog")
    cursor.execute("SET LOCAL TIME ZONE 'Asia/Seoul'")


def install(connection, seed=False):
    """Initialize a fresh schema transactionally; existing tables cause an error."""
    with connection:
        with connection.cursor() as cursor:
            as_owner(cursor)
            cursor.execute("SELECT nspowner::regrole::text FROM pg_namespace WHERE nspname='campaign'")
            row = cursor.fetchone()
            if not row or row[0] != 'campaign_owner':
                raise RuntimeError('campaign schema must already exist and belong to campaign_owner.')
            cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='campaign'")
            if cursor.fetchone()[0]:
                raise RuntimeError('Refusing initialization: campaign schema is not empty.')
            paths = [ROOT / 'database/postgresql_schema.sql']
            paths += sorted((ROOT / 'database/migrations').glob('*.sql'))
            paths += [ROOT / 'database/postgresql_views.sql', ROOT / 'database/postgresql_indexes.sql']
            if seed:
                paths.append(ROOT / 'database/postgresql_seed.sql')
            for path in paths:
                cursor.execute(path.read_text(encoding='utf-8'))
            cursor.execute((ROOT / 'database/postgresql_privileges.sql').read_text(encoding='utf-8'))
