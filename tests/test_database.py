"""Offline SQL/fixture review plus opt-in tests against an isolated real PostgreSQL DB.

Run: python -m unittest discover -s tests -v
Offline checks do NOT establish that PostgreSQL accepted the DDL.
"""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import os
import re
import unittest

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel


ROOT = Path(__file__).resolve().parents[1]
TABLES = {
    'influencer', 'product', 'campaign', 'campaign_influencer',
    'customer', 'orders', 'content',
}


def parse_file(relative):
    source = (ROOT / relative).read_text(encoding='utf-8')
    # sqlglot does not implement PostgreSQL session SET; real DB tests execute it.
    source = re.sub(r'^SET [^;]+;\s*', '', source, flags=re.M)
    return [s for s in sqlglot.parse(
        source,
        read='postgres', error_level=ErrorLevel.RAISE,
    ) if s is not None]


def seed_rows():
    """Read the actual INSERT literals without maintaining a second fixture."""
    result = {}
    for statement in parse_file('database/postgresql_seed.sql'):
        if not isinstance(statement, exp.Insert):
            continue
        table = statement.this.this.name
        columns = [column.name for column in statement.this.expressions]
        rows = []
        for values in statement.expression.expressions:
            row = []
            for value in values.expressions:
                if isinstance(value, exp.Null):
                    row.append(None)
                elif isinstance(value, exp.Boolean):
                    row.append(int(value.this))
                elif isinstance(value, exp.Literal):
                    row.append(value.this if value.is_string else Decimal(value.this))
                else:
                    raise AssertionError(f'Nonliteral seed value: {value}')
            rows.append(dict(zip(columns, row)))
        result[table] = rows
    return result


class SqlReviewTests(unittest.TestCase):
    def test_all_active_sql_parses_as_postgres_without_command_fallback(self):
        for path in [*sorted((ROOT / 'database').glob('postgresql_*.sql')),
                     *sorted((ROOT / 'database/migrations').glob('*.sql'))]:
            if path.name == 'postgresql_privileges.sql':
                continue  # GRANT ALL TABLES / ALTER DEFAULT PRIVILEGES: integration test only.
            with self.subTest(file=path.name):
                statements = parse_file(path.relative_to(ROOT))
                self.assertTrue(statements)
                self.assertFalse(any(isinstance(s, exp.Command) for s in statements))

    def test_exactly_seven_tables_and_no_destructive_bootstrap(self):
        statements = parse_file('database/postgresql_schema.sql')
        creates = [s for s in statements if isinstance(s, exp.Create)]
        self.assertEqual({s.this.this.name for s in creates}, TABLES)
        self.assertEqual(len(creates), 7)
        for path in (ROOT / 'database').glob('postgresql_*.sql'):
            if path.name == 'postgresql_privileges.sql':
                continue
            for statement in parse_file(path.relative_to(ROOT)):
                self.assertNotIsInstance(statement, (exp.Drop, exp.Delete))

    def test_seed_relationships_and_referral_uniqueness(self):
        rows = seed_rows()
        self.assertEqual(set(rows), TABLES)
        participation = {(r['campaign_id'], r['influencer_id'])
                         for r in rows['campaign_influencer']}
        self.assertEqual(len(participation), 7)
        codes = [r['referral_code'] for r in rows['campaign_influencer']]
        self.assertEqual(len(codes), len(set(codes)))
        for table in ('orders', 'content'):
            for row in rows[table]:
                self.assertIn((row['campaign_id'], row['influencer_id']), participation)
        for row in rows['campaign']:
            self.assertLessEqual(row['start_date'], row['end_date'])

    def test_seed_reference_totals_and_rounding(self):
        rows = seed_rows()
        sales = defaultdict(Decimal)
        quantities = defaultdict(Decimal)
        valid_orders = [r for r in rows['orders'] if r['status'] == '결제완료']
        for row in valid_orders:
            key = (row['campaign_id'], row['influencer_id'])
            sales[key] += row['quantity'] * row['unit_price']
            quantities[key] += row['quantity']
        rates = {(r['campaign_id'], r['influencer_id']): r['commission_rate']
                 for r in rows['campaign_influencer']}
        fees = {key: (amount * rates[key] / 100).quantize(
            Decimal('1'), rounding=ROUND_HALF_UP) for key, amount in sales.items()}
        self.assertEqual(len(valid_orders), 6)
        self.assertEqual(sum(quantities.values()), 10)
        self.assertEqual(sum(sales.values()), 203999)
        self.assertEqual(sum(fees.values()), 26650)
        self.assertEqual(sum(sales.values()) - sum(fees.values()), 177349)
        self.assertEqual(dict(sales), {
            (1, 1): 74000, (1, 2): 75000, (2, 1): 30000,
            (2, 3): 15000, (4, 3): 9999,
        })
        self.assertEqual(fees[(4, 3)], 1250)


@unittest.skipUnless(os.getenv('TEST_PG_DATABASE'),
                     'TEST_PG_DATABASE not set; real PostgreSQL tests were not run')
class PostgresIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import secrets
        import psycopg2
        from psycopg2 import sql
        from psycopg2.extras import RealDictCursor
        cls.psycopg2 = psycopg2
        cls.database = os.environ['TEST_PG_DATABASE']
        if not re.fullmatch(r'campaignhub_test_[a-z0-9_]{1,35}', cls.database):
            raise ValueError('Use a NEW campaignhub_test_<suffix> database name')
        cls.settings = dict(host=os.getenv('TEST_PG_HOST', '127.0.0.1'),
                            port=int(os.getenv('TEST_PG_PORT', '5432')),
                            user=os.environ['TEST_PG_USER'], password=os.getenv('TEST_PG_PASSWORD', ''),
                            connect_timeout=5)
        cls.control = psycopg2.connect(dbname='postgres', **cls.settings)
        cls.control.autocommit = True
        cls.addClassCleanup(cls.control.close)
        with cls.control.cursor() as cursor:
            # Never reuse/drop a database that this fixture did not create.
            cursor.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(sql.Identifier(cls.database)))
        cls.addClassCleanup(cls.drop_created_database)
        cls.connection = psycopg2.connect(dbname=cls.database, cursor_factory=RealDictCursor, **cls.settings)
        cls.connection.autocommit = True
        cls.addClassCleanup(cls.connection.close)
        with cls.connection.cursor() as cursor:
            cursor.execute('CREATE SCHEMA campaign')
            cursor.execute('SET search_path=campaign,pg_catalog')
            cursor.execute("SET TIME ZONE 'Asia/Seoul'")
        for name in ('schema',):
            cls.execute_script(ROOT / 'database' / f'postgresql_{name}.sql')
        for path in sorted((ROOT / 'database/migrations').glob('*.sql')):
            cls.execute_script(path)
        for name in ('views', 'indexes', 'seed'):
            cls.execute_script(ROOT / 'database' / f'postgresql_{name}.sql')
        cls.app_user = cls.database + '_app'
        cls.app_password = secrets.token_urlsafe(24)
        with cls.control.cursor() as cursor:
            cursor.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD %s NOSUPERUSER NOCREATEDB NOCREATEROLE').format(
                sql.Identifier(cls.app_user)), (cls.app_password,))
        cls.addClassCleanup(cls.drop_app_role)
        with cls.connection.cursor() as cursor:
            cursor.execute(sql.SQL('GRANT USAGE ON SCHEMA campaign TO {}').format(sql.Identifier(cls.app_user)))
            cursor.execute(sql.SQL('GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA campaign TO {}').format(sql.Identifier(cls.app_user)))
            cursor.execute(sql.SQL('GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA campaign TO {}').format(sql.Identifier(cls.app_user)))
            cursor.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
            cursor.execute(sql.SQL('REVOKE TEMPORARY ON DATABASE {} FROM PUBLIC').format(sql.Identifier(cls.database)))

    @classmethod
    def drop_app_role(cls):
        from psycopg2 import sql
        # Remove only this fixture's role and grants in its own database.
        cls.connection.rollback()
        cls.connection.autocommit = True
        with cls.connection.cursor() as cursor:
            cursor.execute(sql.SQL('DROP OWNED BY {}').format(sql.Identifier(cls.app_user)))
        with cls.control.cursor() as cursor:
            cursor.execute(sql.SQL('DROP ROLE {}').format(sql.Identifier(cls.app_user)))

    @classmethod
    def drop_created_database(cls):
        from psycopg2 import sql
        with cls.control.cursor() as cursor:
            cursor.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(cls.database)))

    @classmethod
    def execute_script(cls, path):
        with cls.connection.cursor() as cursor:
            cursor.execute(path.read_text(encoding='utf-8'))

    def setUp(self):
        self.connection.autocommit = False
        self.report_params = {'start_date': None, 'end_date': None, 'seller_id': None}

    def tearDown(self):
        self.connection.rollback()
        self.connection.autocommit = True

    def execute(self, sql, args=None):
        with self.connection.cursor() as cursor:
            cursor.execute(sql, args)
            return cursor.fetchall() if cursor.description else cursor.rowcount

    def report(self, name):
        sql = (ROOT / 'database' / 'queries' / f'{name}.sql').read_text(encoding='utf-8')
        return self.execute(sql, self.report_params)

    def assert_sql_error(self, code, sql, args=None):
        self.execute('SAVEPOINT expected_failure')
        try:
            with self.assertRaises(self.psycopg2.Error) as raised:
                self.execute(sql, args)
            self.assertIn(raised.exception.pgcode, code if isinstance(code, tuple) else (code,))
        finally:
            self.execute('ROLLBACK TO SAVEPOINT expected_failure')
            self.execute('RELEASE SAVEPOINT expected_failure')

    def test_schema_tables_encoding_and_restricted_app_role(self):
        rows = self.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='campaign' AND table_type='BASE TABLE'")
        self.assertEqual({r['table_name'] for r in rows}, TABLES | {'seller'})
        self.assertEqual(self.execute('SHOW server_encoding')[0]['server_encoding'], 'UTF8')
        self.assertFalse(self.execute("SELECT has_schema_privilege(%s,'campaign','CREATE') AS allowed", (self.app_user,))[0]['allowed'])
        self.assertFalse(self.execute("SELECT has_schema_privilege(%s,'public','CREATE') AS allowed", (self.app_user,))[0]['allowed'])
        self.assertFalse(self.execute('SELECT has_database_privilege(%s,%s,\'TEMP\') AS allowed',
                                      (self.app_user, self.database))[0]['allowed'])
        with self.psycopg2.connect(dbname=self.database, **{**self.settings, 'user': self.app_user, 'password': self.app_password}) as conn:
            with conn.cursor() as cur:
                with self.assertRaises(self.psycopg2.errors.InsufficientPrivilege):
                    cur.execute('CREATE TABLE campaign.must_not_exist (id int)')

    def test_view_totals_and_unique_order_rows(self):
        row = self.execute('SELECT COUNT(*) AS n, COUNT(DISTINCT order_id) AS unique_n, '
                           'SUM(quantity) AS qty, SUM(sales_amount) AS amount FROM v_sale')[0]
        self.assertEqual(row, {'n': 6, 'unique_n': 6, 'qty': 10, 'amount': 203999})

    def test_campaign_and_influencer_commissions_agree(self):
        campaigns = {r['campaign_id']: r for r in self.report('campaign_sales')}
        self.assertEqual({k: (r['total_sales'], r['estimated_commission'])
                          for k, r in campaigns.items()},
                         {1: (149000, 18650), 2: (45000, 6750), 3: (0, 0),
                          4: (9999, 1250), 5: (0, 0)})
        influencers = {r['influencer_id']: r for r in self.report('influencer_sales')}
        self.assertEqual({k: (r['total_sales'], r['estimated_commission'])
                          for k, r in influencers.items()},
                         {1: (104000, 11150), 2: (75000, 11250), 3: (24999, 4250), 4: (0, 0)})
        self.assertEqual(sum(r['estimated_commission'] for r in campaigns.values()), 26650)
        self.assertEqual(sum(r['balance_after_commission'] for r in campaigns.values()), 177349)
        self.assertEqual(influencers[1]['campaign_count'], 3)

    def test_product_and_period_reports(self):
        rows = {r['product_id']: r for r in self.report('product_sales')}
        self.assertEqual({k: (r['total_quantity'], r['total_sales']) for k, r in rows.items()},
                         {1: (6, 149000), 2: (3, 45000), 3: (1, 9999), 4: (0, 0)})
        self.assertEqual(rows[1]['campaign_count'], 2)
        months = self.report('monthly_sales')
        self.assertEqual([(r['sale_month'], r['total_sales']) for r in months],
                         [('2026-09', 9999), ('2026-10', 45000), ('2026-11', 149000)])
        self.report_params.update(start_date='2026-11-01', end_date='2026-11-02')
        self.assertEqual(sum(r['total_sales'] for r in self.report('campaign_sales')), 74000)
        self.assertEqual(len(self.report('daily_sales')), 2)
        self.report_params.update(start_date='2030-01-01', end_date='2030-01-31')
        self.assertEqual(sum(r['total_sales'] for r in self.report('campaign_sales')), 0)
        self.assertFalse(self.report('monthly_sales'))

    def test_composite_foreign_keys_reject_nonparticipating_pairs(self):
        self.assert_sql_error('23503',
            'INSERT INTO orders (customer_id,campaign_id,influencer_id,unit_price,quantity) '
            'VALUES (1,1,4,25000,1)')
        self.assert_sql_error('23503',
            'INSERT INTO content (campaign_id,influencer_id,content_type) VALUES (1,4,%s)', ('릴스',))
        self.assert_sql_error('23503', 'UPDATE campaign SET product_id = 99999 WHERE campaign_id = 1')

    def test_duplicate_participation_referral_and_customer_rejected(self):
        self.assert_sql_error('23505',
            'INSERT INTO campaign_influencer (campaign_id,influencer_id,referral_code,commission_rate) '
            'VALUES (1,1,%s,10)', ('unique-new-code',))
        self.assert_sql_error('23505',
            'INSERT INTO campaign_influencer (campaign_id,influencer_id,referral_code,commission_rate) '
            'VALUES (1,4,%s,10)', ('demo-nov-a',))
        self.assert_sql_error('23505',
            'INSERT INTO customer (customer_name,phone) VALUES (%s,%s)', ('가상 구매자 A', '00000000001'))

    def test_checks_reject_invalid_values(self):
        cases = [
            'UPDATE product SET stock=-1 WHERE product_id=1',
            'UPDATE product SET cost=-1 WHERE product_id=1',
            'UPDATE product SET default_price=-1 WHERE product_id=1',
            "UPDATE product SET product_name=' ' WHERE product_id=1",
            'UPDATE campaign SET sale_price=-1 WHERE campaign_id=1',
            "UPDATE campaign SET end_date='2026-10-31' WHERE campaign_id=1",
            'UPDATE campaign SET commission_rate=100.01 WHERE campaign_id=1',
            'UPDATE campaign_influencer SET commission_rate=-0.01 WHERE campaign_id=1 AND influencer_id=1',
            'UPDATE orders SET quantity=0 WHERE order_id=1',
            'UPDATE orders SET unit_price=-1 WHERE order_id=1',
            'UPDATE influencer SET is_active=2 WHERE influencer_id=1',
            'UPDATE campaign_influencer SET sample_sent=2 WHERE campaign_id=1 AND influencer_id=1',
            "UPDATE customer SET phone='010-1234' WHERE customer_id=1",
            "UPDATE campaign_influencer SET referral_code='bad/code' WHERE campaign_id=1 AND influencer_id=1",
        ]
        for sql in cases:
            with self.subTest(sql=sql):
                self.assert_sql_error('42804' if 'is_active=2' in sql or 'sample_sent=2' in sql else '23514', sql)

    def test_history_deletion_restricted_and_deactivation_preserves_sales(self):
        for sql in (
            'DELETE FROM product WHERE product_id=1',
            'DELETE FROM influencer WHERE influencer_id=1',
            'DELETE FROM campaign WHERE campaign_id=1',
            'DELETE FROM campaign_influencer WHERE campaign_id=1 AND influencer_id=1',
            'DELETE FROM customer WHERE customer_id=1',
        ):
            with self.subTest(sql=sql):
                self.assert_sql_error(('23503', '23001'), sql)
        self.execute('UPDATE influencer SET is_active=FALSE WHERE influencer_id=1')
        self.assertEqual(self.execute('SELECT SUM(sales_amount) AS amount FROM v_sale')[0]['amount'], 203999)

    def test_price_snapshot_survives_campaign_price_change(self):
        self.execute('UPDATE campaign SET sale_price=1 WHERE campaign_id=1')
        self.assertEqual(self.execute('SELECT unit_price FROM orders WHERE order_id=2')[0]['unit_price'], 24000)
        self.assertEqual(self.execute('SELECT SUM(sales_amount) AS amount FROM v_sale')[0]['amount'], 203999)

    def test_cancellation_excluded_and_repeated_update_idempotent(self):
        sql = 'UPDATE orders SET status=%s WHERE order_id=1 AND status=%s'
        self.assertEqual(self.execute(sql, ('취소', '결제완료')), 1)
        self.assertEqual(self.execute(sql, ('취소', '결제완료')), 0)
        self.assertEqual(self.execute('SELECT SUM(sales_amount) AS amount FROM v_sale')[0]['amount'], 153999)
        self.assertEqual(sum(r['estimated_commission'] for r in self.report('campaign_sales')), 21650)
        self.assertEqual(self.execute('SELECT COUNT(*) AS n FROM orders')[0]['n'], 8)

    def test_transaction_rollback_restores_customer_and_order(self):
        self.execute('SAVEPOINT before_order')
        customer_id = self.execute('INSERT INTO customer (customer_name,phone) VALUES (%s,%s) RETURNING customer_id',
                                   ('롤백용 가상 구매자', '00000000009'))[0]['customer_id']
        self.execute('INSERT INTO orders (customer_id,campaign_id,influencer_id,unit_price,quantity) '
                     'VALUES (%s,1,1,25000,1)', (customer_id,))
        self.assert_sql_error('23503',
            'INSERT INTO orders (customer_id,campaign_id,influencer_id,unit_price,quantity) '
            'VALUES (%s,1,4,25000,1)', (customer_id,))
        self.execute('ROLLBACK TO SAVEPOINT before_order')
        self.assertEqual(self.execute('SELECT COUNT(*) AS n FROM customer')[0]['n'], 3)
        self.assertEqual(self.execute('SELECT COUNT(*) AS n FROM orders')[0]['n'], 8)

    def test_empty_sales_returns_zero_rows_and_zero_totals(self):
        self.execute('UPDATE orders SET status=%s', ('취소',))
        self.assertEqual(self.execute('SELECT COUNT(*) AS n FROM v_sale')[0]['n'], 0)
        for name in ('campaign_sales', 'influencer_sales', 'product_sales'):
            self.assertTrue(all(r['total_sales'] == 0 for r in self.report(name)))
        self.assertFalse(self.report('daily_sales'))


if __name__ == '__main__':
    unittest.main()
