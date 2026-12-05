"""Add illustrative media/detail copy only to the original demo products."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from app.db import transaction

examples = [
    (1,'데모 과학 키트','science','작은 호기심이 큰 발견으로.',
     '보고, 만지고, 관찰하는 시간을 위한 과학 활동 키트 예시입니다.',
     '오늘은 우리 집이 작은 실험실\n\n색을 관찰하고, 작은 것들을 확대하며 일상 속 호기심을 발견해 보세요.\n\n구성 예시\n비커 · 나무 돋보기 · 활동 카드 · 보관 상자\n\n사용 안내\n활동 전 구성품을 확인하고 보호자와 함께 사용하세요.\n\n이미지와 설명은 시연용 예시이며 실제 판매 제품의 사양을 의미하지 않습니다.'),
    (2,'데모 놀이 세트','play','쌓고, 맞추고, 상상하는 하루.',
     '자연스러운 나무의 질감과 부드러운 색감으로 채운 놀이 세트 예시입니다.',
     '정답 없이 펼쳐지는 놀이\n\n차곡차곡 쌓아 보고, 모양을 맞춰 보세요. 손끝에서 시작하는 작은 발견이 놀이가 됩니다.\n\n구성 예시\n스태킹 링 · 모양 맞추기 상자 · 원목 블록\n\n사용 안내\n작은 구성품은 보호자 지도하에 사용하고, 사용 후 마른 천으로 정리해 주세요.\n\n이미지와 설명은 시연용 예시이며 실제 판매 제품의 사양을 의미하지 않습니다.'),
    (3,'데모 생활 키트','home','일상에 놓는 작은 여유.',
     '담백한 색감과 편안한 소재로 구성한 생활용품 키트 예시입니다.',
     '매일 사용하는 물건도, 조금 더 기분 좋게\n\n정돈된 공간에 어울리는 크림과 세이지 컬러. 일상의 루틴에 잔잔한 변화를 더해 보세요.\n\n구성 예시\n펌프 용기 · 코튼 타월 · 나무 브러시 · 세라믹 트레이\n\n관리 안내\n제품별 소재에 맞춰 세척하고 충분히 건조한 뒤 보관하세요.\n\n이미지와 설명은 시연용 예시이며 실제 판매 제품의 사양을 의미하지 않습니다.'),
    (4,'데모 미판매 상품','stationery','생각을 차곡차곡 담는 시간.',
     '노트와 필기 도구로 구성한 미니멀 문구 세트 예시입니다.',
     '오늘의 생각을 한 페이지에\n\n작은 메모부터 새로운 아이디어까지. 나만의 기록을 차분하게 시작해 보세요.\n\n구성 예시\n하드커버 노트 · 메모 카드 · 연필 · 자 · 패브릭 파우치\n\n보관 안내\n습기와 직사광선을 피하여 보관하세요.\n\n이미지와 설명은 시연용 예시이며 실제 판매 제품의 사양을 의미하지 않습니다.'),
]

if __name__ == '__main__':
    with create_app().app_context(), transaction() as connection:
        with connection.cursor() as cursor:
            for product_id,name,image,title,description,content in examples:
                image_path=f'images/examples/{image}.webp'
                cursor.execute('UPDATE product SET image_path=COALESCE(image_path,%s),'
                               'description=COALESCE(description,%s),detail_title=COALESCE(detail_title,%s),'
                               'detail_content=COALESCE(detail_content,%s),detail_image_path=COALESCE(detail_image_path,%s) '
                               'WHERE product_id=%s AND product_name=%s AND seller_id IS NULL',
                               (image_path,description,title,content,image_path,product_id,name))
    print('Example photos and detail pages registered for legacy demo products; existing content preserved.')
