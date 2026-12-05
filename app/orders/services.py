from flask import abort

from app.db import execute, query, transaction
from app.tenancy import scope
from app.validation import integer, phone, text, today, ValidationError


def validate_offer(offer):
    if not offer:
        abort(404)
    if (offer['status'] != '진행' or offer['contract_status'] != '계약완료'
            or not offer['product_active'] or not offer['influencer_active']
            or not offer.get('seller_active', 1)
            or not offer['start_date'] <= today() <= offer['end_date']):
        raise ValidationError('현재 주문할 수 없는 캠페인 링크입니다. 판매 기간과 계약 상태를 확인해 주세요.')


def get_offer(code):
    offer = query(
        'SELECT c.*,p.product_name,p.category,p.stock,p.is_active AS product_active,'
        'p.image_path,p.description,p.detail_title,p.detail_content,p.detail_image_path,'
        'i.name,i.is_active AS influencer_active,ci.contract_status,ci.referral_code,ci.influencer_id,'
        'COALESCE(ci.sale_price,c.sale_price) AS effective_price,COALESCE(s.is_active,TRUE) AS seller_active,'
        'COALESCE(s.display_name,%s) AS shop_name '
        'FROM campaign_influencer ci JOIN campaign c ON c.campaign_id=ci.campaign_id '
        'JOIN product p ON p.product_id=c.product_id JOIN influencer i ON i.influencer_id=ci.influencer_id '
        'LEFT JOIN seller s ON s.seller_id=c.seller_id '
        'WHERE ci.referral_code=%s', ('CampaignHub',code), one=True)
    if offer:
        offer['sale_price'] = offer.pop('effective_price')
    return offer


def create_order(code, data):
    quantity = integer(data, 'quantity', '구매 수량', 1)
    customer_name, customer_phone = text(data, 'customer_name', '구매자 이름', 50), phone(data)
    with transaction():
        mapping = query('SELECT campaign_id,influencer_id FROM campaign_influencer WHERE referral_code=%s',
                        (code,), one=True)
        if not mapping:
            abort(404)
        campaign = query('SELECT * FROM campaign WHERE campaign_id=%s FOR UPDATE',
                         (mapping['campaign_id'],), one=True)
        participation = query('SELECT * FROM campaign_influencer WHERE campaign_id=%s AND influencer_id=%s '
                              'AND referral_code=%s FOR UPDATE',
                              (mapping['campaign_id'], mapping['influencer_id'], code), one=True)
        if not campaign or not participation:
            abort(404)
        product = query('SELECT * FROM product WHERE product_id=%s FOR UPDATE',
                        (campaign['product_id'],), one=True)
        influencer = query('SELECT * FROM influencer WHERE influencer_id=%s FOR UPDATE',
                           (mapping['influencer_id'],), one=True)
        seller = query('SELECT is_active FROM seller WHERE seller_id=%s FOR SHARE',
                       (campaign['seller_id'],), one=True) if campaign['seller_id'] else None
        validate_offer({**campaign, **participation,
                        'product_active': product['is_active'], 'influencer_active': influencer['is_active'],
                        'seller_active': seller['is_active'] if seller else 1})
        # Concurrent equal customer identities converge to the same ID.
        customer_id, _ = execute('INSERT INTO customer (customer_name,phone) VALUES (%s,%s) '
                                 'ON CONFLICT ON CONSTRAINT uq_customer_identity '
                                 'DO UPDATE SET customer_name=EXCLUDED.customer_name RETURNING customer_id',
                                 (customer_name, customer_phone))
        order_id, _ = execute('INSERT INTO orders '
                              '(customer_id,campaign_id,influencer_id,unit_price,quantity,ordered_at) '
                              'VALUES (%s,%s,%s,%s,%s,LOCALTIMESTAMP) RETURNING order_id',
                              (customer_id, campaign['campaign_id'], mapping['influencer_id'],
                               participation['sale_price'] if participation['sale_price'] is not None else campaign['sale_price'], quantity))
    return order_id


def cancel_order(order_id):
    with transaction():
        condition, params = scope('c.seller_id')
        if not query('SELECT o.order_id FROM orders o JOIN campaign c ON c.campaign_id=o.campaign_id '
                     f'WHERE o.order_id=%s AND {condition} FOR UPDATE', [order_id]+params, one=True):
            abort(404)
        _, changed = execute("UPDATE orders SET status='취소' WHERE order_id=%s AND status='결제완료'", (order_id,))
    return bool(changed)
