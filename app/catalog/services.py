from flask import abort

from app.db import execute, query, transaction
from app.tenancy import scope, seller_id
from app.media import store_image
from app.validation import choice, day, integer, rate, text, today, ValidationError

CONFIG = {
    'influencers': {
        'title': '인플루언서', 'table': 'influencer', 'pk': 'influencer_id',
        'fields': [('name', '이름', 'text', 50), ('platform', '활동 플랫폼', 'text', 30),
                   ('account_name', 'SNS 계정', 'text', 100), ('contact', '연락 정보', 'text', 100),
                   ('category', '활동 분야', 'text', 50), ('address', '샘플 배송지', 'text', 200),
                   ('is_active', '활성 여부', 'active', 0)],
    },
    'products': {
        'title': '상품', 'table': 'product', 'pk': 'product_id',
        'fields': [('product_name', '상품명', 'text', 100), ('category', '카테고리', 'text', 50),
                   ('cost', '원가', 'number', 0), ('default_price', '기본 판매가', 'number', 0),
                   ('stock', '재고', 'number', 0), ('is_active', '활성 여부', 'active', 0),
                   ('description', '상품 한 줄 소개', 'textarea', 4000),
                   ('detail_title', '상세페이지 제목', 'text', 150),
                   ('detail_content', '상세 설명 · 구성 · 사용 안내', 'textarea', 20000)],
    },
    'campaigns': {
        'title': '캠페인', 'table': 'campaign', 'pk': 'campaign_id',
        'fields': [('campaign_name', '캠페인명', 'text', 30), ('product_id', '상품', 'product', 0),
                   ('sale_price', '공동구매 판매가', 'number', 0), ('start_date', '시작일', 'date', 0),
                   ('end_date', '종료일', 'date', 0), ('status', '운영 상태', 'status', 0),
                   ('commission_rate', '기본 수수료율 (%)', 'rate', 0), ('memo', '운영 메모', 'textarea', 20000)],
    },
}


def config(kind):
    if kind not in CONFIG:
        abort(404)
    return CONFIG[kind]


def get_item(kind, item_id, lock=False):
    cfg = config(kind)
    condition, params = scope()
    row = query(f"SELECT * FROM {cfg['table']} WHERE {cfg['pk']}=%s AND {condition}" + (' FOR UPDATE' if lock else ''),
                [item_id] + params, one=True)
    if not row:
        abort(404)
    return row


def save(kind, data, item_id=None, files=None):
    cfg = config(kind)
    if kind == 'influencers':
        values = {field: text(data, field, label, limit, field in ('name', 'platform'))
                  for field, label, field_type, limit in cfg['fields'] if field_type == 'text'}
        values['is_active'] = bool(integer(data, 'is_active', '활성 여부', maximum=1))
    elif kind == 'products':
        values = {'product_name': text(data, 'product_name', '상품명', 100),
                  'category': text(data, 'category', '카테고리', 50, False)}
        values.update({key: integer(data, key, label) for key, label in
                       [('cost', '원가'), ('default_price', '기본 판매가'), ('stock', '재고')]})
        values['is_active'] = bool(integer(data, 'is_active', '활성 여부', maximum=1))
        values.update({key: text(data, key, label, limit, False) for key, label, limit in
                       [('description','상품 소개',4000),('detail_title','상세페이지 제목',150),
                        ('detail_content','상세 설명',20000)]})
    else:
        values = {'campaign_name': text(data, 'campaign_name', '캠페인명', 30),
                  'product_id': integer(data, 'product_id', '상품', 1),
                  'sale_price': integer(data, 'sale_price', '판매가'),
                  'start_date': day(data, 'start_date'), 'end_date': day(data, 'end_date'),
                  'status': choice(data, 'status', ('예정', '진행', '종료')),
                  'commission_rate': rate(data), 'memo': text(data, 'memo', '메모', 20000, False)}
        if values['end_date'] < values['start_date']:
            raise ValidationError('종료일은 시작일보다 빠를 수 없습니다.')
        if values['status'] == '진행' and not values['start_date'] <= today() <= values['end_date']:
            raise ValidationError('진행 상태는 오늘이 판매 기간에 포함될 때만 설정할 수 있습니다.')
    with transaction():
        old = get_item(kind, item_id, lock=True) if item_id else None
        if not old:
            values['seller_id'] = seller_id()
        if kind == 'campaigns':
            if old and old['product_id'] != values['product_id'] and query(
                'SELECT order_id FROM orders WHERE campaign_id=%s LIMIT 1', (item_id,), one=True):
                raise ValidationError('주문 이력이 있는 캠페인의 상품은 변경할 수 없습니다.')
            condition, params = scope()
            product = query(f'SELECT * FROM product WHERE product_id=%s AND {condition} FOR UPDATE',
                            [values['product_id']] + params, one=True)
            if not product:
                raise ValidationError('등록된 상품을 선택해 주세요.')
            owner = old['seller_id'] if old else product['seller_id']
            if product['seller_id'] != owner:
                raise ValidationError('같은 판매자에게 속한 상품만 연결할 수 있습니다.')
            if not old:
                values['seller_id'] = owner
            if not product['is_active'] and (not old or old['product_id'] != values['product_id']):
                raise ValidationError('비활성 상품으로 새 캠페인을 만들 수 없습니다.')
        if kind == 'products' and files:
            for field, upload_key in [('image_path','image'), ('detail_image_path','detail_image')]:
                path = store_image(files.get(upload_key))
                if path:
                    values[field] = path
        columns = list(values)
        if item_id:
            execute(f"UPDATE {cfg['table']} SET " + ','.join(f'{key}=%s' for key in columns)
                    + f" WHERE {cfg['pk']}=%s", [values[key] for key in columns] + [item_id])
        else:
            item_id, _ = execute(f"INSERT INTO {cfg['table']} (" + ','.join(columns) + ') VALUES ('
                                 + ','.join(['%s'] * len(columns)) + f") RETURNING {cfg['pk']}", list(values.values()))
    return item_id
