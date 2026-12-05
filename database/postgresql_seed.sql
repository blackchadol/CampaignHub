SET search_path = campaign, pg_catalog;
SET TIME ZONE 'Asia/Seoul';

-- Fictional fixtures, fixed Korea-local dates, no real personal information.
-- NEW / EMPTY demo or test database only. Not an upsert or reset script.


INSERT INTO influencer
    (influencer_id, name, platform, account_name, contact, category, address, is_active)
VALUES
    (1, '데모 크리에이터 가', 'Instagram', 'demo_creator_a', 'creator-a@example.invalid', '육아', '시연용 가상 배송지 A', TRUE),
    (2, '데모 크리에이터 나', 'YouTube', 'demo_creator_b', 'creator-b@example.invalid', '교육', '시연용 가상 배송지 B', TRUE),
    (3, '데모 크리에이터 다', 'Blog', 'demo_creator_c', 'creator-c@example.invalid', '라이프스타일', '시연용 가상 배송지 C', FALSE),
    (4, '데모 크리에이터 라', 'Instagram', 'demo_creator_d', NULL, '과학', NULL, TRUE);

INSERT INTO product
    (product_id, product_name, category, cost, default_price, stock, is_active)
VALUES
    (1, '데모 과학 키트', '교육', 10000, 30000, 100, TRUE),
    (2, '데모 놀이 세트', '육아', 6000, 18000, 60, TRUE),
    (3, '데모 생활 키트', '생활', 3000, 12000, 20, TRUE),
    (4, '데모 미판매 상품', '교육', 0, 0, 0, FALSE);

INSERT INTO campaign
    (campaign_id, campaign_name, product_id, sale_price, start_date, end_date, status, commission_rate, memo)
VALUES
    (1, '11월 과학 공동구매', 1, 25000, '2026-11-01', '2026-11-30', '진행', 10.00, '주문 2는 가격 변경 전 단가 24000원'),
    (2, '10월 놀이 공동구매', 2, 15000, '2026-10-01', '2026-10-31', '종료', 12.50, '참여 취소 전 주문은 판매 이력에 유지'),
    (3, '12월 과학 사전기획', 1, 24000, '2026-12-01', '2026-12-31', '예정', 8.00, '판매 실적 없음'),
    (4, '9월 하루 생활 공구', 3, 9999, '2026-09-15', '2026-09-15', '종료', 12.50, '당일 캠페인 및 원 단위 반올림 검증'),
    (5, '11월 생활 공동구매', 3, 9999, '2026-11-01', '2026-11-30', '진행', 10.00, '계약완료이나 아직 주문 없음');

INSERT INTO campaign_influencer
    (campaign_id, influencer_id, contract_status, sample_sent, referral_code, commission_rate)
VALUES
    (1, 1, '계약완료', TRUE, 'demo-nov-a', 10.00),
    (1, 2, '계약완료', FALSE, 'demo-nov-b', 15.00),
    (2, 1, '계약완료', TRUE, 'demo-oct-a', 12.50),
    (2, 3, '취소', TRUE, 'demo-oct-c', 20.00),
    (3, 4, '협의중', FALSE, 'demo-dec-d', 8.00),
    (4, 3, '계약완료', TRUE, 'demo-sep-c', 12.50),
    (5, 1, '계약완료', FALSE, 'demo-nov-home-a', 10.00);

INSERT INTO customer (customer_id, customer_name, phone)
VALUES (1, '가상 구매자 A', '00000000001'),
       (2, '가상 구매자 B', '00000000002'),
       (3, '가상 구매자 C', '00000000003');

INSERT INTO orders
    (order_id, customer_id, campaign_id, influencer_id, unit_price, quantity, ordered_at, status)
VALUES
    (1, 1, 1, 1, 25000, 2, '2026-11-02 09:00:00', '결제완료'),
    (2, 2, 1, 1, 24000, 1, '2026-11-01 12:00:00', '결제완료'),
    (3, 3, 1, 2, 25000, 3, '2026-11-03 14:00:00', '결제완료'),
    (4, 1, 1, 2, 25000, 2, '2026-11-04 10:00:00', '취소'),
    (5, 2, 2, 1, 15000, 2, '2026-10-10 10:00:00', '결제완료'),
    (6, 3, 2, 3, 15000, 1, '2026-10-20 15:00:00', '결제완료'),
    (7, 1, 2, 3, 15000, 4, '2026-10-21 15:00:00', '취소'),
    (8, 2, 4, 3, 9999, 1, '2026-09-15 23:59:59', '결제완료');

INSERT INTO content (content_id, campaign_id, influencer_id, content_type, upload_date, url)
VALUES
    (1, 1, 1, '릴스', '2026-11-01', 'https://example.invalid/content/1'),
    (2, 1, 1, '피드', '2026-11-02', 'https://example.invalid/content/2'),
    (3, 1, 2, '스토리', '2026-11-03', 'https://example.invalid/content/3'),
    (4, 2, 3, '블로그', '2026-10-15', 'https://example.invalid/content/4'),
    (5, 4, 3, '피드', '2026-09-15', NULL);

SELECT setval(pg_get_serial_sequence('campaign.influencer', 'influencer_id'), (SELECT MAX(influencer_id) FROM campaign.influencer), true);
SELECT setval(pg_get_serial_sequence('campaign.product', 'product_id'), (SELECT MAX(product_id) FROM campaign.product), true);
SELECT setval(pg_get_serial_sequence('campaign.campaign', 'campaign_id'), (SELECT MAX(campaign_id) FROM campaign.campaign), true);
SELECT setval(pg_get_serial_sequence('campaign.customer', 'customer_id'), (SELECT MAX(customer_id) FROM campaign.customer), true);
SELECT setval(pg_get_serial_sequence('campaign.orders', 'order_id'), (SELECT MAX(order_id) FROM campaign.orders), true);
SELECT setval(pg_get_serial_sequence('campaign.content', 'content_id'), (SELECT MAX(content_id) FROM campaign.content), true);

