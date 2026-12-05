from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
from PIL import Image
import unittest
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from app import create_app
from app.auth.routes import _attempts
from app.db import query
from app.db import execute, transaction
from app.operations.services import save_participation
from app.orders.services import cancel_order, create_order
from app.validation import ValidationError
import test_database as database_tests


@unittest.skipUnless(os.getenv('TEST_PG_DATABASE'), 'Real PostgreSQL connection not configured')
class AppIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Reuse the safe fresh-schema setup; imported as a module to avoid duplicate discovery.
        fixture = database_tests.PostgresIntegrationTests
        cls.fixture = fixture
        try:
            fixture.setUpClass()
        except Exception:
            fixture.doClassCleanups()
            raise
        cls.addClassCleanup(fixture.doClassCleanups)
        cls.directory = tempfile.TemporaryDirectory(prefix='campaignhub-auth-')
        cls.addClassCleanup(cls.directory.cleanup)
        admin = Path(cls.directory.name) / 'admin.json'
        cls.password = secrets.token_urlsafe(20)
        admin.write_text(json.dumps({'username': 'test-admin',
                                    'password_hash': generate_password_hash(cls.password)}), encoding='utf-8')
        cls.app = create_app({
            'TESTING': True, 'SECRET_KEY': secrets.token_urlsafe(32),
            'DB_HOST': os.getenv('TEST_PG_HOST', '127.0.0.1'),
            'DB_PORT': int(os.getenv('TEST_PG_PORT', '5432')),
            'DB_USER': fixture.app_user,
            'DB_PASSWORD': fixture.app_password,
            'DB_NAME': fixture.database, 'ADMIN_FILE': str(admin),
            'UPLOAD_FOLDER': str(Path(cls.directory.name) / 'uploads'),
        })

    def setUp(self):
        with self.fixture.connection.cursor() as cursor:
            for table in ('content', 'orders', 'customer', 'campaign_influencer', 'campaign', 'product', 'influencer','seller'):
                cursor.execute('DELETE FROM ' + table)
        self.fixture.execute_script(database_tests.ROOT / 'database' / 'postgresql_seed.sql')
        self.client = self.app.test_client()
        _attempts.clear()
        for module in ('app.orders.services', 'app.orders.routes', 'app.catalog.services'):
            patcher = patch(module + '.today', return_value=date(2026, 11, 15))
            patcher.start()
            self.addCleanup(patcher.stop)

    def sql(self, sql, args=None):
        with self.fixture.connection.cursor() as cursor:
            cursor.execute(sql, args)
            return cursor.fetchall() if cursor.description else cursor.rowcount

    def post(self, path, data, form_path=None, follow=False):
        page = self.client.get(form_path or path)
        match = re.search(r'name="csrf_token" value="([^"]+)"', page.text)
        self.assertIsNotNone(match, form_path or path)
        return self.client.post(path, data={**data, 'csrf_token': match.group(1)}, follow_redirects=follow)

    def login(self):
        response = self.post('/admin/login', {'username': 'test-admin', 'password': self.password})
        self.assertEqual(response.status_code, 302)

    def test_auth_csrf_and_logout(self):
        self.assertEqual(self.client.get('/admin/orders').status_code, 302)
        self.assertEqual(self.client.post('/admin/login', data={'username': 'test-admin'}).status_code, 400)
        self.assertEqual(self.post('/admin/login', {'username': 'test-admin', 'password': 'wrong'}).status_code, 401)
        self.login()
        page = self.client.get('/admin/')
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.headers['Cache-Control'], 'no-store')
        self.assertEqual(self.client.post('/admin/orders/1/cancel').status_code, 400)
        self.assertEqual(self.sql('SELECT status FROM orders WHERE order_id=1')[0]['status'], '결제완료')
        response = self.post('/admin/logout', {}, '/admin/')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get('/admin/').status_code, 302)

    def test_all_screens_and_not_found(self):
        self.login()
        for path in ('/', '/admin/', '/admin/influencers', '/admin/influencers/new', '/admin/influencers/1',
                     '/admin/influencers/1/edit', '/admin/products', '/admin/products/new', '/admin/products/1',
                     '/admin/campaigns', '/admin/campaigns/1', '/admin/campaigns/1/edit', '/admin/samples',
                     '/admin/contents', '/admin/contents/new', '/admin/contents/1/edit', '/admin/orders',
                     '/admin/orders/1', '/admin/analytics', '/buy/demo-nov-a'):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        for path in ('/admin/products/999999', '/admin/unknown', '/admin/orders/99999', '/buy/missing', '/receipt/1','/campaign/1'):
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_catalog_create_edit_validation_and_participation(self):
        self.login()
        response = self.post('/admin/influencers/new', {'name': '테스트 크리에이터', 'platform': 'Blog', 'is_active': '1'})
        self.assertEqual(response.status_code, 302)
        influencer_id = int(response.location.split('/')[-1])
        response = self.post(f'/admin/influencers/{influencer_id}/edit',
                             {'name': '변경 크리에이터', 'platform': 'Blog', 'is_active': '0'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.sql('SELECT is_active FROM influencer WHERE influencer_id=%s', (influencer_id,))[0]['is_active'], 0)
        product = {'product_name': '테스트 상품', 'cost': '500', 'default_price': '1000', 'stock': '3', 'is_active': '1'}
        self.assertEqual(self.post('/admin/products/new', {**product, 'stock': '-1'}).status_code, 400)
        response = self.post('/admin/products/new', product)
        product_id = int(response.location.split('/')[-1])
        campaign = {'campaign_name': '테스트 캠페인', 'product_id': product_id, 'sale_price': '900',
                    'start_date': '2026-11-01', 'end_date': '2026-11-30', 'status': '진행', 'commission_rate': '9.50'}
        self.assertEqual(self.post('/admin/campaigns/new', {**campaign, 'commission_rate': '100.001'}).status_code, 400)
        self.assertEqual(self.post('/admin/campaigns/new', {**campaign, 'end_date': '2026-10-30'}).status_code, 400)
        self.assertEqual(self.post('/admin/campaigns/new', {**campaign, 'product_id': '999999'}).status_code, 400)
        response = self.post('/admin/campaigns/new', campaign)
        campaign_id = int(response.location.split('/')[-1])
        path = f'/admin/campaigns/{campaign_id}'
        data = {'influencer_id': '1', 'contract_status': '契約', 'commission_rate': '8'}
        self.post(path+'/participation', data, path)
        self.assertFalse(self.sql('SELECT * FROM campaign_influencer WHERE campaign_id=%s', (campaign_id,)))
        data['contract_status'] = '계약완료'
        self.post(path+'/participation', data, path)
        self.post(path+'/participation', {**data, 'commission_rate': '11.00'}, path)
        rows = self.sql('SELECT * FROM campaign_influencer WHERE campaign_id=%s', (campaign_id,))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['commission_rate'], 11)
        self.assertRegex(rows[0]['referral_code'], r'^[A-Za-z0-9_-]{1,30}$')

    def test_valid_order_price_tampering_and_private_receipt(self):
        response = self.post('/buy/demo-nov-a', {'quantity': '2', 'customer_name': '가상 신규 고객',
                             'phone': '000-0000-0009', 'unit_price': '1', 'influencer_id': '4', 'campaign_id': '3'})
        self.assertEqual(response.status_code, 302)
        order_id = int(response.location.split('/')[-1])
        record = self.sql('SELECT * FROM orders WHERE order_id=%s', (order_id,))[0]
        self.assertEqual((record['unit_price'], record['campaign_id'], record['influencer_id']), (25000, 1, 1))
        self.assertEqual(self.client.get(response.location).status_code, 200)
        self.assertEqual(self.app.test_client().get(response.location).status_code, 404)
        self.assertEqual(self.sql('SELECT stock FROM product WHERE product_id=1')[0]['stock'], 100)

    def test_quantity_contract_period_and_inactive_rejection(self):
        data = {'quantity': '1', 'customer_name': '테스트 고객', 'phone': '00000000009'}
        with self.app.app_context():
            for quantity in ('0', '-1', '1.5', 'x'):
                with self.subTest(quantity=quantity), self.assertRaises(ValidationError):
                    create_order('demo-nov-a', {**data, 'quantity': quantity})
            for sql in ("UPDATE campaign_influencer SET contract_status='취소' WHERE campaign_id=1 AND influencer_id=1",
                        "UPDATE campaign SET status='종료' WHERE campaign_id=1",
                        "UPDATE campaign SET start_date='2026-11-16' WHERE campaign_id=1",
                        "UPDATE campaign SET end_date='2026-11-14' WHERE campaign_id=1",
                        'UPDATE influencer SET is_active=FALSE WHERE influencer_id=1',
                        'UPDATE product SET is_active=FALSE WHERE product_id=1'):
                with self.subTest(sql=sql):
                    self.sql(sql)
                    with self.assertRaises(ValidationError):
                        create_order('demo-nov-a', data)
                    self.sql("UPDATE campaign_influencer SET contract_status='계약완료' WHERE campaign_id=1 AND influencer_id=1")
                    self.sql("UPDATE campaign SET status='진행',start_date='2026-11-01',end_date='2026-11-30' WHERE campaign_id=1")
                    self.sql('UPDATE influencer SET is_active=TRUE WHERE influencer_id=1')
                    self.sql('UPDATE product SET is_active=TRUE WHERE product_id=1')
        self.assertEqual(self.sql('SELECT COUNT(*) n FROM orders')[0]['n'], 8)

    def test_service_rollback_after_customer_creation(self):
        import app.orders.services as services
        original = services.execute

        def fail_order(sql, args=None):
            if sql.startswith('INSERT INTO orders'):
                raise RuntimeError('injected failure')
            return original(sql, args)

        with self.app.app_context(), patch.object(services, 'execute', side_effect=fail_order):
            with self.assertRaises(RuntimeError):
                create_order('demo-nov-a', {'quantity': '1', 'customer_name': '롤백 고객', 'phone': '00000000009'})
        self.assertEqual(self.sql('SELECT COUNT(*) n FROM customer')[0]['n'], 3)
        self.assertEqual(self.sql('SELECT COUNT(*) n FROM orders')[0]['n'], 8)

    def test_concurrent_customer_creation_and_duplicate_cancel(self):
        def place_order(_index):
            with self.app.app_context():
                return create_order('demo-nov-a', {'quantity': '1', 'customer_name': '동시 주문 고객', 'phone': '00000000009'})

        with ThreadPoolExecutor(max_workers=2) as pool:
            order_ids = list(pool.map(place_order, range(2)))
        self.assertEqual(len(set(order_ids)), 2)
        self.assertEqual(self.sql('SELECT COUNT(*) n FROM customer WHERE phone=%s', ('00000000009',))[0]['n'], 1)

        def cancel(_index):
            with self.app.app_context():
                return cancel_order(order_ids[0])

        with ThreadPoolExecutor(max_workers=2) as pool:
            changes = list(pool.map(cancel, range(2)))
        self.assertEqual(sorted(changes), [False, True])

    def test_sample_content_and_unsafe_url(self):
        self.login()
        self.post('/admin/samples/1/2', {'sample_sent': '1'}, '/admin/samples')
        self.assertEqual(self.sql('SELECT sample_sent FROM campaign_influencer WHERE campaign_id=1 AND influencer_id=2')[0]['sample_sent'], 1)
        self.post('/admin/samples/2/3', {'sample_sent': '1'}, '/admin/samples')
        content = {'campaign_id': '1', 'influencer_id': '1', 'content_type': '릴스',
                   'upload_date': '2026-11-10', 'url': 'https://example.invalid/new'}
        self.assertEqual(self.post('/admin/contents/new', {**content, 'influencer_id': '4'}).status_code, 400)
        self.assertEqual(self.post('/admin/contents/new', {**content, 'url': 'javascript:alert(1)'}).status_code, 400)
        self.assertEqual(self.post('/admin/contents/new', content).status_code, 302)
        self.assertEqual(self.sql('SELECT COUNT(*) n FROM content')[0]['n'], 6)
        self.assertEqual(self.post('/admin/contents/1/edit', {**content, 'content_type': '피드'}).status_code, 302)

    def test_campaign_product_history_freeze_and_filters(self):
        self.login()
        data = {'campaign_name': '11월 과학 공동구매', 'product_id': '2', 'sale_price': '25000',
                'start_date': '2026-11-01', 'end_date': '2026-11-30', 'status': '진행', 'commission_rate': '10'}
        self.assertEqual(self.post('/admin/campaigns/1/edit', data).status_code, 400)
        self.assertEqual(self.sql('SELECT product_id FROM campaign WHERE campaign_id=1')[0]['product_id'], 1)
        self.assertEqual(self.client.get('/admin/analytics?start_date=2026-12-31&end_date=2026-01-01').status_code, 400)
        self.assertEqual(self.client.get('/admin/orders?start_date=bad').status_code, 400)
        self.assertEqual(self.client.get('/admin/influencers?q=%27+OR+1%3D1+--').status_code, 200)

    def signup(self, email='shop-a@example.invalid', name='브랜드 에이'):
        password = secrets.token_urlsafe(16)
        response = self.post('/seller/signup', {'display_name':name,'email':email,
                             'password':password,'password_confirm':password})
        self.assertEqual(response.status_code,302)
        with self.client.session_transaction() as state:
            owner = state['seller_id']
        return owner,password

    def test_seller_signup_validation_login_and_admin_preservation(self):
        admin_path = Path(self.app.config['ADMIN_FILE'])
        before = admin_path.read_bytes()
        data={'display_name':'새 판매자','email':'shop@example.invalid','password':'short','password_confirm':'short'}
        self.assertEqual(self.post('/seller/signup',data).status_code,400)
        owner,password=self.signup(email='shop@example.invalid')
        row=self.sql('SELECT * FROM seller WHERE seller_id=%s',(owner,))[0]
        self.assertNotEqual(row['password_hash'],password)
        self.assertEqual(self.client.get('/admin/').status_code,200)
        self.post('/admin/logout',{},'/admin/')
        duplicate={**data,'email':'SHOP@example.invalid','password':password,'password_confirm':password}
        self.assertEqual(self.post('/seller/signup',duplicate).status_code,400)
        self.assertEqual(self.post('/admin/login',{'username':'shop@example.invalid','password':password}).status_code,302)
        self.assertEqual(admin_path.read_bytes(),before)
        self.post('/admin/logout',{},'/admin/')
        self.login()
        self.assertIn('203,999',self.client.get('/admin/').text)

    def test_https_session_cookie_is_secure(self):
        response=self.client.get('/seller/signup',base_url='https://example.test')
        self.assertEqual(response.status_code,200)
        self.assertIn('Secure;',response.headers.get('Set-Cookie',''))

    def test_referral_collision_retries_without_aborting_transaction(self):
        with self.app.app_context(), patch('app.operations.services.secrets.token_urlsafe',
                                          side_effect=['demo-nov-a', 'unique-collision-retry']):
            save_participation(1, {'influencer_id': '4', 'contract_status': '계약완료',
                                   'commission_rate': '7.25'})
        self.assertEqual(self.sql('SELECT referral_code FROM campaign_influencer '
                                  'WHERE campaign_id=1 AND influencer_id=4')[0]['referral_code'],
                         'unique-collision-retry')

    def test_nested_transaction_failure_preserves_outer_work(self):
        with self.app.app_context(), transaction():
            execute("INSERT INTO product (product_name) VALUES ('outer')")
            try:
                with transaction():
                    execute("INSERT INTO product (product_name) VALUES ('inner')")
                    raise ValueError('nested failure')
            except ValueError:
                pass
            execute("INSERT INTO product (product_name) VALUES ('after')")
        rows = self.sql("SELECT product_name FROM product WHERE product_name IN ('outer','inner','after')")
        self.assertEqual({r['product_name'] for r in rows}, {'outer', 'after'})

    def test_boolean_filters_forms_and_inclusive_end_date(self):
        self.login()
        self.assertEqual(self.client.get('/admin/samples?sent=1').status_code, 200)
        self.assertEqual(self.client.get('/admin/samples?sent=0').status_code, 200)
        page = self.client.get('/admin/products/4/edit')
        self.assertIn('value="0" selected', page.text)
        self.assertEqual(self.client.get('/admin/orders?end_date=2026-09-15').status_code, 200)

    def test_seller_ownership_filters_and_direct_object_access(self):
        owner,_=self.signup()
        response=self.post('/admin/products/new',{'product_name':'A전용 비공개 관리상품','cost':'10',
                           'default_price':'30000','stock':'5','is_active':'1'})
        product_id=int(response.location.split('/')[-1])
        response=self.post('/admin/influencers/new',{'name':'A전용 크리에이터','platform':'Blog','is_active':'1'})
        influencer_id=int(response.location.split('/')[-1])
        campaign={'campaign_name':'A전용 캠페인','product_id':str(product_id),'sale_price':'27000',
                  'start_date':'2026-11-01','end_date':'2026-11-30','status':'진행','commission_rate':'10'}
        response=self.post('/admin/campaigns/new',campaign)
        campaign_id=int(response.location.split('/')[-1])
        self.post(f'/admin/campaigns/{campaign_id}/participation',{'influencer_id':str(influencer_id),
                  'contract_status':'계약완료','commission_rate':'10','sale_price':'26000'},f'/admin/campaigns/{campaign_id}')
        self.assertEqual(self.sql('SELECT seller_id FROM product WHERE product_id=%s',(product_id,))[0]['seller_id'],owner)
        self.client=self.app.test_client()
        second,_=self.signup('shop-b@example.invalid','브랜드 비')
        self.assertNotEqual(owner,second)
        for path in ('/admin/','/admin/products','/admin/influencers','/admin/campaigns','/admin/analytics',
                     '/admin/orders','/admin/samples','/admin/contents','/admin/contents/new'):
            page=self.client.get(path)
            self.assertEqual(page.status_code,200,path)
            self.assertNotIn('A전용',page.text,path)
            self.assertNotIn('203,999',page.text,path)
        for path in (f'/admin/products/{product_id}',f'/admin/products/{product_id}/edit',
                     f'/admin/influencers/{influencer_id}',f'/admin/campaigns/{campaign_id}',
                     '/admin/orders/1','/admin/contents/1/edit'):
            self.assertEqual(self.client.get(path).status_code,404,path)
        self.assertEqual(self.post('/admin/campaigns/new',campaign).status_code,400)
        response=self.post(f'/admin/campaigns/{campaign_id}/participation',{'influencer_id':str(influencer_id),
                           'contract_status':'취소','commission_rate':'0'},'/admin/campaigns')
        self.assertEqual(response.status_code,404)
        self.assertEqual(self.post('/admin/orders/1/cancel',{},'/admin/').status_code,404)
        self.assertEqual(self.post('/admin/samples/1/1',{'sample_sent':'0'},'/admin/samples').status_code,404)

    def test_product_image_upload_validation_and_detail_copy(self):
        self.signup()
        data={'product_name':'이미지 테스트 상품','cost':'10','default_price':'100','stock':'1','is_active':'1',
              'detail_title':'상품 상세 제목','detail_content':'첫 번째 특징\n두 번째 특징<script>alert(1)</script>'}
        invalid={**data,'image':(BytesIO(b'<svg onload=alert(1)></svg>'),'unsafe.svg')}
        self.assertEqual(self.post('/admin/products/new',invalid).status_code,400)
        buffer=BytesIO()
        Image.new('RGB',(20,20),'green').save(buffer,'PNG')
        buffer.seek(0)
        response=self.post('/admin/products/new',{**data,'image':(buffer,'../../photo.png')})
        self.assertEqual(response.status_code,302)
        product_id=int(response.location.split('/')[-1])
        record=self.sql('SELECT * FROM product WHERE product_id=%s',(product_id,))[0]
        self.assertRegex(record['image_path'],r'^uploads/[0-9a-f]{40}\.webp$')
        image=Path(self.app.config['UPLOAD_FOLDER'])/record['image_path'].split('/')[-1]
        self.assertTrue(image.exists())
        self.assertEqual(self.client.get(response.location).status_code,200)
        self.assertNotIn('<script>alert(1)</script>',self.client.get(response.location).text)
        self.post(f'/admin/products/{product_id}/edit',data)
        self.assertEqual(self.sql('SELECT image_path FROM product WHERE product_id=%s',(product_id,))[0]['image_path'],record['image_path'])

    def test_creator_pages_are_independent_with_distinct_prices(self):
        self.sql('UPDATE campaign_influencer SET sale_price=19000 WHERE campaign_id=1 AND influencer_id=1')
        self.sql('UPDATE campaign_influencer SET sale_price=15000 WHERE campaign_id=1 AND influencer_id=2')
        first=self.client.get('/buy/demo-nov-a')
        second=self.client.get('/buy/demo-nov-b')
        self.assertEqual(first.status_code,200)
        self.assertIn('19,000',first.text)
        self.assertNotIn('15,000',first.text)
        self.assertNotIn('demo-nov-b',first.text)
        self.assertNotIn('데모 크리에이터 나',first.text)
        self.assertNotIn('다른 캠페인',first.text)
        self.assertNotIn('href="/"',first.text)
        self.assertIn('15,000',second.text)
        self.assertNotIn('19,000',second.text)
        landing=self.client.get('/')
        self.assertNotIn('demo-nov-a',landing.text)
        self.assertNotIn('11월 과학 공동구매',landing.text)
        self.assertEqual(self.client.get('/campaign/1').status_code,404)
        response=self.post('/buy/demo-nov-a',{'quantity':'2','customer_name':'가상 구매자','phone':'00000000009','unit_price':'1'})
        order_id=int(response.location.split('/')[-1])
        self.assertEqual(self.sql('SELECT unit_price FROM orders WHERE order_id=%s',(order_id,))[0]['unit_price'],19000)
        self.assertNotIn('다른 캠페인',self.client.get(response.location).text)
        self.assertIn('/buy/demo-nov-a',self.client.get(response.location).text)


if __name__ == '__main__':
    unittest.main()
