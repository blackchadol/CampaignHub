"""Read-only MySQL snapshot -> empty PostgreSQL campaign schema, with full validation.

Requires requirements-migration.txt; see DEPLOYMENT.md for credential variables.
No DROP, DELETE, TRUNCATE or MySQL writes. Target changes commit only after validation.
"""
import argparse
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
import os

import pymysql
from psycopg2 import sql
from psycopg2.extras import execute_values

from pg_tools import admin_connection, as_owner

TABLES = ('seller', 'influencer', 'product', 'campaign', 'campaign_influencer', 'customer', 'orders', 'content')
KEYS = {t: (('campaign_id', 'influencer_id') if t == 'campaign_influencer'
            else ('order_id' if t == 'orders' else t + '_id',)) for t in TABLES}


def canonical(value):
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, (int, Decimal)):
        return str(Decimal(value).normalize())
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise ValueError('Unexpected source data type: ' + type(value).__name__)


def normalize(row, columns):
    result = list(row)
    for i, (_, kind) in enumerate(columns):
        if kind == 'boolean' and result[i] is not None:
            if result[i] not in (0, 1, False, True):
                raise ValueError('Invalid Boolean value')
            result[i] = bool(result[i])
        if kind in ('date', 'timestamp without time zone') and result[i] is not None:
            if not isinstance(result[i], (date, datetime)):
                raise ValueError('Invalid/zero date; reconcile source export before importing')
    return tuple(result)


def update_digest(digest, row):
    digest.update(json.dumps([canonical(v) for v in row], ensure_ascii=False,
                             separators=(',', ':')).encode('utf-8') + b'\n')


def migrate(source, target):
    summary = {}
    try:
        with source.cursor() as src:
            src.execute('SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            src.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            # Capture counters as well as current rows; deleted IDs must not be reused.
            src.execute('SELECT TABLE_NAME,AUTO_INCREMENT,ENGINE FROM information_schema.TABLES '
                        'WHERE TABLE_SCHEMA=%s', (source.db.decode() if isinstance(source.db, bytes) else source.db,))
            metadata = {name: (counter, engine) for name, counter, engine in src.fetchall()}
        if any(t not in metadata or metadata[t][1] != 'InnoDB' for t in TABLES):
            raise RuntimeError('Expected all eight final-schema InnoDB source tables; source is never modified.')
        with target:
            with target.cursor() as dst:
                as_owner(dst)
                # Prevent writes throughout emptiness checks, copy and validation.
                dst.execute(sql.SQL('LOCK TABLE {} IN ACCESS EXCLUSIVE MODE').format(
                    sql.SQL(',').join(sql.Identifier('campaign', t) for t in TABLES)))
                for table in TABLES:
                    dst.execute(sql.SQL('SELECT COUNT(*) FROM {}').format(sql.Identifier('campaign', table)))
                    if dst.fetchone()[0]:
                        raise RuntimeError('Target is not empty: ' + table)
                for table in TABLES:
                    dst.execute('SELECT column_name,data_type FROM information_schema.columns '
                                "WHERE table_schema='campaign' AND table_name=%s ORDER BY ordinal_position", (table,))
                    columns = dst.fetchall()
                    names = [c[0] for c in columns]
                    with source.cursor(pymysql.cursors.SSCursor) as src:
                        # Identifiers come exclusively from inspected target schema and fixed table names.
                        if any(not n.replace('_', '').isalnum() for n in names) or not columns:
                            raise RuntimeError('Unexpected target columns')
                        src.execute('SHOW COLUMNS FROM `' + table + '`')
                        source_names = {r[0] for r in src.fetchall()}
                        if source_names != set(names):
                            raise RuntimeError('Source/target schema mismatch: ' + table)
                        src.execute('SELECT ' + ','.join('`' + n + '`' for n in names) + ' FROM `' + table
                                    + '` ORDER BY ' + ','.join('`' + n + '`' for n in KEYS[table]))
                        digest = hashlib.sha256()
                        count, nulls = 0, [0] * len(columns)
                        insert = sql.SQL('INSERT INTO {} ({}) VALUES %s').format(
                            sql.Identifier('campaign', table), sql.SQL(',').join(map(sql.Identifier, names)))
                        while True:
                            batch = src.fetchmany(500)
                            if not batch:
                                break
                            batch = [normalize(row, columns) for row in batch]
                            for row in batch:
                                update_digest(digest, row)
                                nulls = [n + (v is None) for n, v in zip(nulls, row)]
                            execute_values(dst, insert, batch, page_size=500)
                            count += len(batch)
                    check = hashlib.sha256()
                    actual_count, actual_nulls = 0, [0] * len(columns)
                    dst.execute(sql.SQL('SELECT {} FROM {} ORDER BY {}').format(
                        sql.SQL(',').join(map(sql.Identifier, names)), sql.Identifier('campaign', table),
                        sql.SQL(',').join(map(sql.Identifier, KEYS[table]))))
                    while True:
                        rows = dst.fetchmany(500)
                        if not rows:
                            break
                        for row in rows:
                            update_digest(check, row)
                            actual_nulls = [n + (v is None) for n, v in zip(actual_nulls, row)]
                        actual_count += len(rows)
                    if (count, nulls, digest.digest()) != (actual_count, actual_nulls, check.digest()):
                        raise RuntimeError('Count/NULL/value digest validation failed: ' + table)
                    summary[table] = {'rows': count, 'null_counts': dict(zip(names, nulls)), 'values_verified': True}
                # Row-for-row view validation includes Korean-local dates and exact numeric values.
                view_columns = ('order_id', 'campaign_id', 'influencer_id', 'product_id', 'sale_date',
                                'quantity', 'unit_price', 'sales_amount')
                select_view = 'SELECT ' + ','.join(view_columns) + ' FROM v_sale ORDER BY order_id'
                with source.cursor(pymysql.cursors.SSCursor) as src:
                    src.execute(select_view)
                    dst.execute(select_view)
                    while True:
                        left, right = src.fetchmany(500), dst.fetchmany(500)
                        if [[canonical(v) for v in r] for r in left] != [[canonical(v) for v in r] for r in right]:
                            raise RuntimeError('v_sale values differ')
                        if not left:
                            break
                sequences = {}
                for table in TABLES:
                    if len(KEYS[table]) != 1:
                        continue
                    pk = KEYS[table][0]
                    dst.execute(sql.SQL('SELECT MAX({}) FROM {}').format(
                        sql.Identifier(pk), sql.Identifier('campaign', table)))
                    next_id = max((dst.fetchone()[0] or 0) + 1, metadata[table][0] or 1)
                    dst.execute('SELECT n.nspname,c.relname FROM pg_class c '
                                'JOIN pg_namespace n ON n.oid=c.relnamespace '
                                'WHERE c.oid=pg_get_serial_sequence(%s,%s)::regclass', ('campaign.' + table, pk))
                    sequence = dst.fetchone()
                    # ALTER RESTART is transactional, unlike setval(). Owner-only DDL.
                    dst.execute(sql.SQL('ALTER SEQUENCE {} RESTART WITH {}').format(
                        sql.Identifier(*sequence), sql.Literal(next_id)))
                    dst.execute(sql.SQL('SELECT last_value,is_called FROM {}').format(sql.Identifier(*sequence)))
                    if dst.fetchone() != (next_id, False):
                        raise RuntimeError('Sequence verification failed: ' + table)
                    sequences[table] = next_id
                dst.execute('SET CONSTRAINTS ALL IMMEDIATE')
                summary['validation'] = {'pk_fk_checks': 'enforced on every insert', 'v_sale': 'all rows equal',
                                         'sequence_next_values': sequences}
    finally:
        source.rollback()
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--copy', action='store_true', required=True, help='Copy into an empty initialized target')
    parser.parse_args()
    source = pymysql.connect(host=os.getenv('MYSQL_HOST', '127.0.0.1'),
                             port=int(os.getenv('MYSQL_PORT', '3306')),
                             database=os.environ['MYSQL_DATABASE'], user=os.environ['MYSQL_USER'],
                             password=os.environ['MYSQL_PASSWORD'], charset='utf8mb4',
                             autocommit=False, connect_timeout=5)
    try:
        target = admin_connection()
        try:
            summary = migrate(source, target)
        finally:
            target.close()
    finally:
        source.close()
    # Counts only: never print row values, password hashes, buyer identities or credentials.
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        # Driver exception text can contain row values, connection info or hashes.
        code = getattr(error, 'pgcode', None) or type(error).__name__
        raise SystemExit('Migration failed; target transaction rolled back. Diagnostic code: ' + str(code)) from None
