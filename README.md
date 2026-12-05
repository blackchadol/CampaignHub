<<<<<<< HEAD
# CampaignHub

Flask·PostgreSQL 기반 인플루언서 공동구매 운영 시스템입니다. 판매자 가입·독립 워크스페이스, 상품 이미지·상세페이지, 인플루언서별 가격·구매 링크, 주문·취소·성과 분석을 제공합니다. 실제 결제·배송 서비스는 아닙니다.

운영 기준은 사용자 선택에 따라 **Python 3.11 이상**, PostgreSQL 13 이상입니다. 기존 필수 라이브러리를 유지하여 Python 3.9에서는 설치할 수 없습니다. RHEL 서버는 변경하지 않았으며 실제 검증 환경은 Windows / Python 3.13.11 / PostgreSQL 18.6입니다.

## 설치와 실행

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# .env가 없는 새 환경에서만 복사한 후 DB_PASSWORD와 SECRET_KEY를 설정
Copy-Item .env.example .env
.\.venv\Scripts\python.exe scripts/serve.py
```

별도로 초기화한 PostgreSQL이 필요합니다. 현재 보존된 기존 `.env`는 MySQL 설정이므로 실행 전 PostgreSQL DB_HOST/DB_PORT=5432/DB_NAME/DB_USER=campaign_app/DB_PASSWORD로 변경하거나 OS 환경변수로 덮어써야 합니다. 기존 MySQL 데이터·관리자 JSON·이미지는 변경하지 않았습니다. `scripts/local_mysql.py`의 시작/초기화 기능은 비활성화했습니다.

앱은 시작 시 DDL을 실행하지 않습니다. 관리자 PG* 자격 증명으로 `scripts/migrate.py --init`을 실행하면 비어 있는 campaign 스키마만 초기화합니다. 실제 업무 데이터 이전에는 --seed를 붙이지 않습니다. 모든 명령·최소 권한 설정·백업·롤백은 [DEPLOYMENT.md](DEPLOYMENT.md)를 참고하세요.

Windows는 Waitress를 사용합니다. Linux는 `/opt/campaignhub/venv/bin/gunicorn --bind 127.0.0.1:8000 wsgi:app`으로 실행하며 Nginx/systemd/환경파일 예제는 deployment/에 있습니다.

## 사용 방법

- 홈: http://127.0.0.1:5000/ · 로그인: /admin/login · 가입: /seller/signup
- 판매자는 상품·인플루언서·캠페인을 등록하고 참여 설정에서 개별 가격·수수료·계약 상태를 관리합니다.
- 계약완료·진행 상태·판매 기간 내 전용 /buy/<code> 링크로 주문합니다. 다른 크리에이터 가격·링크를 페이지에 표시하지 않습니다.
- 단가는 서버 조회값으로 주문에 보존됩니다. 가격 변경은 기존 주문 금액을 바꾸지 않습니다.
- 판매자는 자신의 데이터만 관리하며 기존 admin은 전체 데이터를 관리합니다. 기존 .local/admin.json을 보존하면 관리자 인증을 유지합니다.
- JPG/PNG/WebP 업로드는 파일당 8MB·요청 18MB 이하이며 실제 이미지 검증 후 임의 이름 WebP로 저장합니다. 재선택하지 않으면 기존 이미지를 유지합니다.
- 샘플 발송·콘텐츠 등록·주문/취소·매출/수수료 분석을 지원합니다. 재고는 수동 관리 값입니다.

## 테스트와 이전

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
# 전용 TEST_PG_HOST/PORT/USER/PASSWORD 지정 시 새 테스트 DB를 만들어 실행
.\.venv\Scripts\python.exe scripts/run_tests.py
```

접속 설정이 없으면 DB 테스트는 건너뜁니다. 현재 검증에서는 **37개 테스트를 전부 통과**했고, 별도 MySQL 8.4.13 가상 데이터 37행을 PostgreSQL 18.6으로 이전해 값·NULL·뷰·시퀀스·오류 롤백을 검증했습니다. 실제 업무 데이터 이전, PostgreSQL 13/RHEL/Gunicorn/Nginx 실행과 브라우저 시각 검증은 수행하지 않았습니다.

원본 MySQL SQL은 database/mysql에 참고 자료로 보관합니다. 웹 런타임은 MySQL 라이브러리를 사용하지 않으며 데이터 이전 도구만 requirements-migration.txt의 PyMySQL을 사용합니다. 상세 변경·제한·보안 개선 사항은 [MIGRATION_REPORT.md](MIGRATION_REPORT.md), 이전 도구는 [database/migration](database/migration/README.md)을 참고하세요.

이메일 확인·비밀번호 재설정·실제 결제/배송/수수료 지급·자동 재고 차감은 미구현입니다. docs/의 이전 MySQL 설계·진행 문서는 당시 구현 기록이며 현재 배포 기준은 루트의 두 문서입니다. 기존 UI/CSS/JS는 유지했습니다.
=======
# CampaignHub
>>>>>>> 95f6a098b8351ca6b2b435b9afc55d2f13eae3be
