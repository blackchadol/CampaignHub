import secrets
from flask import abort

from app.catalog.services import get_item
from app.db import execute, query, transaction
from app.tenancy import scope
from app.validation import choice, day, integer, rate, url, ValidationError


def save_participation(campaign_id, data):
    influencer_id = integer(data, 'influencer_id', '인플루언서', 1)
    contract = choice(data, 'contract_status', ('협의중', '계약완료', '취소'))
    commission = rate(data)
    sale_price = integer(data, 'sale_price', '개별 판매가') if str(data.get('sale_price','')).strip() else None
    with transaction():
        campaign = get_item('campaigns', campaign_id, lock=True)
        old = query('SELECT * FROM campaign_influencer WHERE campaign_id=%s AND influencer_id=%s FOR UPDATE',
                    (campaign_id, influencer_id), one=True)
        influencer = get_item('influencers', influencer_id, lock=True)
        if influencer['seller_id'] != campaign['seller_id']:
            raise ValidationError('같은 판매자에게 속한 인플루언서만 참여할 수 있습니다.')
        if not old and not influencer['is_active']:
            raise ValidationError('비활성 인플루언서는 신규 참여할 수 없습니다.')
        if old:
            execute('UPDATE campaign_influencer SET contract_status=%s,commission_rate=%s,sale_price=%s '
                    'WHERE campaign_id=%s AND influencer_id=%s',
                    (contract, commission, sale_price, campaign_id, influencer_id))
        else:
            for attempt in range(3):
                _, inserted = execute('INSERT INTO campaign_influencer '
                            '(campaign_id,influencer_id,contract_status,commission_rate,referral_code,sale_price) '
                            'VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT ON CONSTRAINT uq_participation_referral DO NOTHING',
                            (campaign_id, influencer_id, contract, commission, secrets.token_urlsafe(18),sale_price))
                if inserted:
                    break
            else:
                raise ValidationError('고유 링크를 발급하지 못했습니다. 다시 시도해 주세요.')


def save_content(data, content_id=None):
    campaign_id = integer(data, 'campaign_id', '캠페인', 1)
    influencer_id = integer(data, 'influencer_id', '인플루언서', 1)
    content_type = choice(data, 'content_type', ('릴스', '피드', '스토리', '블로그'))
    uploaded, address = day(data, 'upload_date', required=False), url(data)
    if content_id:
        condition, params = scope('c.seller_id')
        if not query('SELECT ct.content_id FROM content ct JOIN campaign c ON c.campaign_id=ct.campaign_id '
                     f'WHERE ct.content_id=%s AND {condition}', [content_id]+params, one=True):
            abort(404)
    with transaction():
        get_item('campaigns', campaign_id, lock=True)
        if not query('SELECT campaign_id FROM campaign_influencer WHERE campaign_id=%s AND influencer_id=%s FOR UPDATE',
                     (campaign_id, influencer_id), one=True):
            raise ValidationError('선택한 캠페인에 참여한 인플루언서만 등록할 수 있습니다.')
        if content_id:
            if not query('SELECT content_id FROM content WHERE content_id=%s FOR UPDATE', (content_id,), one=True):
                abort(404)
            execute('UPDATE content SET campaign_id=%s,influencer_id=%s,content_type=%s,upload_date=%s,url=%s '
                    'WHERE content_id=%s', (campaign_id, influencer_id, content_type, uploaded, address, content_id))
        else:
            content_id, _ = execute('INSERT INTO content (campaign_id,influencer_id,content_type,upload_date,url) '
                                   'VALUES (%s,%s,%s,%s,%s) RETURNING content_id',
                                   (campaign_id, influencer_id, content_type, uploaded, address))
    return content_id


def set_sample(campaign_id, influencer_id, data):
    sent = bool(integer(data, 'sample_sent', '샘플 발송 여부', maximum=1))
    with transaction():
        get_item('campaigns', campaign_id, lock=True)
        row = query('SELECT * FROM campaign_influencer WHERE campaign_id=%s AND influencer_id=%s FOR UPDATE',
                    (campaign_id, influencer_id), one=True)
        if not row:
            abort(404)
        if sent and row['contract_status'] == '취소':
            raise ValidationError('계약 취소된 참여 관계에는 샘플을 발송할 수 없습니다.')
        execute('UPDATE campaign_influencer SET sample_sent=%s WHERE campaign_id=%s AND influencer_id=%s',
                (sent, campaign_id, influencer_id))
