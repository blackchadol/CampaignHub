# CampaignHub 배포 안내

이 문서는 운영자가 실행할 절차입니다. 이번 작업에서 실제 RHEL 서버에 접속하거나 설정을 변경하지 않았습니다. 사용자가 선택한 운영 기준은 **Python 3.11 이상**입니다. 현재 서버의 Python 3.9.25로 requirements.txt를 설치하지 마세요. 기존 시스템 Python은 그대로 두고, RHEL에서 제공/승인된 별도 Python 3.11 이상으로 venv를 만듭니다. PostgreSQL 13 문법을 사용하지만 실제 PG13/RHEL 검증은 아직 필요합니다.

## Windows 개발 환경

Python 3.11 이상과 별도의 로컬 PostgreSQL이 필요합니다. 기존 MySQL 데이터 디렉터리는 그대로 보존하세요. 기존 `.env`를 덮어쓰지 말고 안전한 위치에 보관한 후 `.env.example`의 PostgreSQL 설정을 반영합니다. OS 환경변수가 .env보다 우선합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env   # .env가 없는 새 환경에서만 실행
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

출력한 무작위 값을 SECRET_KEY에 넣고 DB_PASSWORD는 로컬 PostgreSQL 앱 계정의 비밀번호로 설정합니다. DB_HOST=127.0.0.1, DB_PORT=5432, DB_NAME=campaignhub, DB_USER=campaign_app을 사용합니다. .env와 비밀번호를 Git/공유 로그에 넣지 마세요. COOKIE_SECURE=0/TRUST_PROXY=0은 로컬 HTTP 개발용이고 운영에서는 아래 설정을 사용합니다.

DB 초기화·권한 부여 후 실행합니다.

```powershell
.\.venv\Scripts\python.exe scripts/serve.py
# 또는 로컬 Flask 개발 서버
.\.venv\Scripts\python.exe run.py
```

웹 주소는 http://127.0.0.1:5000/ 이고 관리자/판매자 로그인은 /admin/login, 판매자 가입은 /seller/signup입니다. 기존 `.local/admin.json`을 유지하면 관리자 자격 증명은 그대로입니다. 새 환경에서만 `python scripts/create_admin.py --generate`를 실행할 수 있습니다. 기존 파일이 있으면 --generate는 변경을 거부합니다. .local/admin-login.txt는 초기 평문 자격 증명이므로 전달 후 보관 정책에 따라 별도 관리하세요.

## PostgreSQL 초기화와 역할

운영 환경에 존재하는 database campaignhub, schema campaign, owner campaign_owner(NOLOGIN), app campaign_app을 사용합니다. 관리자/마이그레이션 계정은 별도 로그인 계정이고 campaign_owner로 SET ROLE할 권한이 필요합니다. 앱 계정에 owner 멤버십·DDL·CREATEDB·CREATEROLE·SUPERUSER를 부여하지 않습니다.

관리자 연결에서 먼저 상태를 확인하세요.

```sql
SELECT current_database(), version();
SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole
FROM pg_roles WHERE rolname IN ('campaign_owner','campaign_app');
SELECT nspname, pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname='campaign';
SELECT datname, pg_get_userbyid(datdba) FROM pg_database WHERE datname='campaignhub';
SELECT pg_has_role('campaign_app','campaign_owner','MEMBER'); -- false여야 함
```

campaign 스키마와 DB 소유자가 campaign_owner인지 확인합니다. DB는 UTF8이어야 합니다. 초기화 대상에 업무 테이블이 이미 있다면 아래 명령을 실행하지 말고 백업/버전 상태부터 확인하세요. 초기화 도구는 기존 테이블을 삭제하지 않습니다.

접속 비밀번호는 libpq의 PGPASSFILE(운영에서 소유자만 읽는 0600 파일) 또는 작업 세션의 비밀 환경변수로 전달합니다. 앱 DB_*와 관리자 PG*는 별개입니다. Windows 예:

```powershell
$env:PGHOST='127.0.0.1'
$env:PGPORT='5432'
$env:PGDATABASE='campaignhub'
$env:PGUSER='실제_마이그레이션_관리자'
$env:PGPASSFILE='C:\secure\campaignhub.pgpass'
.\.venv\Scripts\python.exe scripts/migrate.py --init
```

Linux 예:

```bash
export PGHOST=127.0.0.1 PGPORT=5432 PGDATABASE=campaignhub
export PGUSER=실제_마이그레이션_관리자 PGPASSFILE=/secure/campaignhub.pgpass
/opt/campaignhub/venv/bin/python /opt/campaignhub/scripts/migrate.py --init
```

`--seed`는 새 데모/테스트 DB에서만 붙입니다. 실제 MySQL 데이터 이전 대상에는 seed를 넣지 않습니다. 도구는 postgresql_schema.sql → migrations/*.sql → postgresql_views.sql → postgresql_indexes.sql → 선택적 seed → postgresql_privileges.sql을 하나의 트랜잭션으로 실행합니다. 실패하면 전부 롤백합니다.

수동 psql 실행이 필요한 경우 `psql -X -v ON_ERROR_STOP=1 --single-transaction -f ...`를 사용하고 SET ROLE campaign_owner, 위 순서, 기존 스키마가 비어 있다는 조건을 유지하세요. schema.sql 등 짧은 이름은 psql `\ir` 래퍼입니다. Python 드라이버에는 postgresql_*.sql 본문을 사용하세요. 앱 시작 시 자동 DDL은 없습니다. 이후 추가 변경은 기존 database/migrations에 버전 파일을 추가하고 관리자가 별도로 검토·실행합니다. --init은 업그레이드 명령이 아닙니다.

초기화 후 관리자 연결로 확인합니다.

```sql
SELECT has_schema_privilege('campaign_app','campaign','USAGE'); -- true
SELECT has_schema_privilege('campaign_app','campaign','CREATE'); -- false
SELECT has_schema_privilege('campaign_app','public','CREATE'); -- false
SELECT has_database_privilege('campaign_app','campaignhub','CREATE'); -- false
SELECT has_database_privilege('campaign_app','campaignhub','TEMP'); -- false
SELECT has_table_privilege('campaign_app','campaign.orders','SELECT,INSERT,UPDATE,DELETE'); -- true
SELECT has_sequence_privilege('campaign_app','campaign.orders_order_id_seq','USAGE'); -- true
SELECT n.nspname,c.relname,pg_get_userbyid(c.relowner)
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='campaign' AND c.relkind IN ('r','v','S'); -- campaign_owner
```

기존의 잘못된 권한/역할 멤버십이 남아 있으면 관리자가 확인 후 교정해야 합니다. 앱 계정은 데이터베이스·스키마·테이블·시퀀스의 소유자가 아니어야 합니다.

## MySQL 기존 데이터 전환

원본 업무 서비스의 쓰기를 중단하고 MySQL 백업·이미지·관리자 JSON을 별도로 확보합니다. 원본 DB는 삭제/ALTER하지 않습니다. 이전 전용 SELECT 계정을 DBA가 준비하거나 기존 읽기 전용 계정을 사용합니다. 원본은 seller/media 마이그레이션까지 적용된 8개 테이블이어야 합니다. 구형/추가 열/zero date는 중단되므로 별도 복제본에서 먼저 정리하세요.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-migration.txt
$env:MYSQL_HOST='127.0.0.1'
$env:MYSQL_PORT='3307'
$env:MYSQL_DATABASE='campaignhub'
$env:MYSQL_USER='실제_SELECT_전용계정'
# MYSQL_PASSWORD는 보안 입력/비밀 환경변수로 설정
# 대상 관리자 PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSFILE도 앞 절처럼 지정
.\.venv\Scripts\python.exe scripts/migrate_mysql_to_postgresql.py --copy
```

CLI는 모든 검증을 통과해야 커밋하고 수량/NULL 통계와 시퀀스 다음 값만 출력합니다. 비어 있지 않은 대상은 거부하며 원본에는 쓰지 않습니다. 실패 시 대상 트랜잭션을 롤백하고 SQLSTATE/오류 종류만 표시합니다. 민감한 원본 행이나 드라이버 예외 전문을 공유 로그로 남기지 않습니다. 실패 코드는 관리자 권한의 별도 진단/복제본 조사에 사용하세요. 이미 이전된 대상에 --copy를 재실행하거나 임의로 비우지 마세요.

MySQL collation과 PostgreSQL의 고객 이름 중복/악센트 비교는 완전히 같지 않습니다. 대표 이름, 영문 대소문자, 조합형 한글/악센트, NULL, 날짜, 가격, 판매자별 통계를 실제 데이터로 대조합니다. PostgreSQL 13에서는 nondeterministic collation의 LIKE 제약도 있으므로 전역 collation을 임의 변경하지 않습니다.

DB에 있는 image_path는 파일을 포함하지 않습니다. app/static/uploads의 실제 파일을 `/var/lib/campaignhub/uploads`로 옮기고 소유권/읽기 권한을 맞춥니다. 예시 정적 이미지는 소스에 포함됩니다. 기존 관리자 JSON은 `/etc/campaignhub/admin.json`으로 안전하게 복사합니다. 실제 업무 데이터 전환은 이번 작업에서 실행하지 않았습니다.

## RHEL 9.9 설치

아래는 실제 운영자가 서버에서 실행할 예입니다. 기존 계정 campaignhub와 기존 PostgreSQL은 유지합니다. 방화벽/VPN/SSH 정책은 기존 정책에 맞춰 운영자가 적용하세요.

1. `python3.11 --version`으로 별도 Python을 확인합니다. 없다면 조직에서 승인한 RHEL 저장소/절차로 Python 3.11 이상과 venv/pip를 준비합니다. /usr/bin/python3 심볼릭 링크나 시스템 Python을 교체하지 않습니다.
2. 관리자 계정으로 private Git 저장소의 검토한 commit/tag를 `/opt/campaignhub`에 체크아웃합니다. Git 인증에 런타임 campaignhub 계정을 사용하거나 비밀 토큰을 소스에 저장하지 않습니다. 현재 작업 폴더는 Git 저장소가 아니므로 별도로 private 저장소 등록이 필요합니다.
3. 전용 venv를 만들고 의존성을 설치합니다. 버전은 requirements.txt와 constraints.txt에 고정되어 있습니다.

```bash
cd /opt/campaignhub
python3.11 -m venv venv
venv/bin/python -m pip install -r requirements.txt
venv/bin/python -m pip check
sudo install -d -m 0750 -o root -g campaignhub /etc/campaignhub
sudo install -d -m 0750 -o campaignhub -g campaignhub /var/lib/campaignhub
# Nginx가 업로드를 읽을 수 있어야 하므로 이 하위 디렉터리는 0755
sudo install -d -m 0755 -o campaignhub -g campaignhub /var/lib/campaignhub/uploads
sudo install -m 0640 -o root -g campaignhub deployment/campaignhub.env.example /etc/campaignhub/campaignhub.env
```

소스/venv는 배포 관리자 소유로 두고 campaignhub에는 읽기·디렉터리 탐색 권한만 줍니다. Nginx도 `/opt/campaignhub/app/static`의 상위 디렉터리를 탐색하고 파일을 읽을 수 있어야 합니다. 운영 프로세스의 쓰기는 `/var/lib/campaignhub/uploads`에만 허용합니다. 설정과 관리자 JSON은 root:campaignhub 0640입니다.

`/etc/campaignhub/campaignhub.env`를 안전한 편집기로 채웁니다. 실제 DB_PASSWORD, 충분히 무작위인 SECRET_KEY, 실제 도메인의 PUBLIC_BASE_URL/TRUSTED_HOSTS를 지정합니다. `LOAD_DOTENV=0`, `FLASK_DEBUG=0`, `COOKIE_SECURE=1`, `TRUST_PROXY=1`, `ADMIN_FILE=/etc/campaignhub/admin.json`, `UPLOAD_FOLDER=/var/lib/campaignhub/uploads`를 사용합니다. systemd EnvironmentFile은 shell export 구문 없이 KEY=VALUE 형식이고 필요하면 값을 따옴표로 감쌉니다. 관리자 PG*·MySQL 자격 증명은 서비스 환경파일에 넣지 않습니다.

애플리케이션 계정은 /etc/campaignhub/admin.json을 읽을 수 있어야 합니다. 원본 관리자 JSON을 옮긴 뒤 0640/root:campaignhub로 설정합니다. 최초 계정 생성이 필요하면 안전한 초기 구성 작업에서 create_admin.py로 만든 해시 JSON만 복사하세요. 기존 파일을 새 암호로 임의 덮어쓰지 않습니다.

## Gunicorn과 systemd

수동 기동 명령은 아래와 같습니다. 운영 환경변수는 호출 전에 설정되어 있어야 하며 systemd EnvironmentFile은 수동 실행에 자동 적용되지 않습니다. 비밀 파일을 shell에 무조건 source하지 말고 정식 서비스 사용을 권장합니다.

```bash
/opt/campaignhub/venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 3 --timeout 30 --forwarded-allow-ips 127.0.0.1 wsgi:app
```

systemd 예제에는 campaignhub 사용자, WorkingDirectory, EnvironmentFile, 재시작 정책, 읽기 전용 시스템 보호, 업로드 경로 쓰기 허용이 들어 있습니다. 기존 PostgreSQL 서비스 이름은 환경마다 다를 수 있으므로 After=postgresql.service를 실제 이름과 비교하세요.

```bash
sudo install -m 0644 deployment/campaignhub.service /etc/systemd/system/campaignhub.service
sudo systemctl daemon-reload
sudo systemctl enable --now campaignhub
sudo systemctl status campaignhub
sudo journalctl -u campaignhub --since today
```

관리자 설정 변경·의존성 변경에는 restart를 사용합니다. 코드만 바꾼 경우 검증 후 reload가 가능하지만 실패 감지와 버전 일치를 위해 배포 정책을 따르세요. 기본 Gunicorn access log는 켜지 않아 개인 구매 링크/요청 쿼리가 접근 로그에 저장되지 않습니다. 운영 로그 보존/열람 권한도 제한하세요.

## Nginx·TLS·SELinux·방화벽

deployment/nginx.conf의 도메인과 TLS 인증서 경로를 실제 값으로 바꾸고 기존 기본 서버 설정과 중복되지 않도록 검토합니다. HTTP는 HTTPS로 이동하며 미지정 HTTP Host는 거부합니다. 업로드는 `/static/uploads/` → `/var/lib/campaignhub/uploads/`, 다른 정적 파일은 `/opt/campaignhub/app/static/`에서 읽습니다. 두 alias의 끝 `/`를 유지하고 업로드에 실행 핸들러를 연결하지 않습니다. client_max_body_size는 Flask의 18MB와 맞춥니다.

Nginx는 X-Forwarded-For를 `$remote_addr`로, X-Forwarded-Proto를 `$scheme`으로 **덮어씁니다**. 여러 프록시를 추가하면 신뢰 hop 수와 헤더 정책을 함께 다시 검토하세요. 앱의 TRUST_PROXY=1은 이 단일 프록시와 loopback Gunicorn 바인딩을 전제로 합니다. 외부에서 8000/5432로 접근할 수 없어야 합니다. 요청 URI/개인 링크가 남지 않도록 예제에서는 Nginx access log도 끕니다.

SELinux는 Enforcing 상태를 유지합니다. 필요한 관리 도구가 준비된 경우 운영자가 다음을 검토/적용합니다.

```bash
sudo semanage fcontext -a -t httpd_sys_content_t '/opt/campaignhub/app/static(/.*)?'
sudo semanage fcontext -a -t httpd_sys_content_t '/var/lib/campaignhub(/.*)?'
sudo restorecon -Rv /opt/campaignhub/app/static /var/lib/campaignhub
# acl 도구와 nginx 사용자 기준. 이미지와 정적 파일만 Nginx에 허용.
sudo setfacl -m u:nginx:--x /opt/campaignhub /opt/campaignhub/app /var/lib/campaignhub
sudo setfacl -R -m u:nginx:rX /opt/campaignhub/app/static /var/lib/campaignhub/uploads
# UMask=0027로 생성되는 새 이미지에도 Nginx 읽기 권한 상속.
sudo setfacl -d -m u:nginx:r-x /var/lib/campaignhub/uploads
sudo setsebool -P httpd_can_network_connect on
sudo nginx -t
sudo systemctl reload nginx
```

fcontext 규칙이 이미 있으면 내용을 먼저 확인하고 -m으로 조정하세요. 위 ACL은 Nginx의 상위 디렉터리 탐색, 기존 이미지 읽기, 새 이미지 읽기 상속을 설정합니다. nginx 사용자 이름이 다르면 실제 서비스 사용자로 바꾸고 비밀 설정 디렉터리에는 적용하지 않습니다. Gunicorn의 실제 SELinux 도메인과 파일 쓰기 정책은 `ps -eZ` 및 감사 로그로 확인합니다. 문제를 해결하기 위해 SELinux를 끄거나 전체 경로에 0777을 주지 않습니다.

Firewalld에서는 지정한 외부 zone에 HTTP/HTTPS만 열고 SSH/VPN은 기존 관리 정책을 유지합니다. 8000과 5432는 외부 공개 규칙에 추가하지 않습니다. 인증서 갱신과 nginx reload 절차도 운영 정책에 포함하세요. 이 설정은 실제 서버에서 실행 검증하지 않았습니다.

## 검증

업무 DB가 아닌 전용 테스트 서버/관리자에서 실행합니다. 아래 계정은 새 테스트 DB 생성과 임시 앱 역할 생성/회수를 위해 CREATEDB/CREATEROLE 권한이 필요합니다. 테스트는 새 campaignhub_test_<무작위> DB만 만들고 자신이 만든 DB/역할만 정리합니다. 업무 DB를 TEST_PG_DATABASE로 지정할 수 없습니다.

```powershell
$env:TEST_PG_HOST='127.0.0.1'
$env:TEST_PG_PORT='5432'
$env:TEST_PG_USER='실제_전용테스트_관리자'
# TEST_PG_PASSWORD는 비밀 환경변수로 설정
.\.venv\Scripts\python.exe scripts/run_tests.py
```

연결 설정 없이 실행하면 DB 테스트는 건너뛰고 정적/런타임 테스트만 실행합니다. 건너뜀은 성공 검증이 아닙니다. RHEL의 Python 3.11+/PG13 테스트 서버에서 동일 테스트를 다시 실행한 후 Gunicorn 기동·Nginx HTTPS·정적/업로드 표시·가입/로그인·폼 저장·주문/취소·판매자 격리·집계를 실제 브라우저로 확인하세요. 현재 로컬에서는 PG18/Python3.13 자동 테스트 37개와 분리된 MySQL→PG 이전 검증을 통과했습니다.

## 백업과 복원

앱 자격 증명 대신 백업 권한이 있는 별도 관리자/백업 계정과 비밀 pgpass를 사용합니다. 원본과 호환되는 pg_dump/pg_restore 버전을 확인하세요. 백업은 Git 외부의 접근 제한·암호화·별도 저장 정책을 적용합니다.

```bash
umask 077
pg_dump -h 127.0.0.1 -p 5432 -U 실제_백업계정 -Fc -f /secure/backups/campaignhub-20261205.dump campaignhub
# 별도 새 DB로 복원해 검증. 기존 DB를 지우거나 --clean으로 덮어쓰지 않음.
createdb -h 127.0.0.1 -U 실제_관리자 -O campaign_owner campaignhub_restore_20261205
pg_restore -h 127.0.0.1 -U 실제_관리자 --exit-on-error --single-transaction --dbname campaignhub_restore_20261205 /secure/backups/campaignhub-20261205.dump
```

DB dump는 이미지 파일과 관리자 JSON/환경파일을 포함하지 않습니다. `/var/lib/campaignhub/uploads`, `/etc/campaignhub/admin.json`, 환경파일도 별도 보호 백업합니다. 최초 재해 복구 시 DB 역할/소유권을 먼저 재생성해야 하므로 역할 정의와 권한 구성도 안전하게 보관합니다. 정기적으로 별도 DB에 실제 복원하고 행 수·뷰·시퀀스·이미지 표시까지 확인하세요. 운영 백업/복원은 이번 작업에서 실행하지 않았습니다.

## 서비스 업데이트와 롤백

1. 현재 소스 commit/tag, requirements/constraints, 환경파일, DB dump, 이미지/관리자 파일을 보존합니다. 코드와 백업에 비밀을 섞지 않습니다.
2. 별도 staging 환경에서 새 commit과 의존성을 설치하고 같은 Python/PG 버전으로 테스트합니다. DDL 변경은 앱 시작과 분리하여 관리자가 검토/백업 후 적용합니다.
3. 변경 시간을 정하고 서비스를 중지한 후 검토한 commit과 venv를 반영합니다. 비밀 설정·업로드를 소스 배포로 덮어쓰지 않습니다. systemd 설정이 바뀌면 daemon-reload 후 restart합니다.
4. HTTPS/로그인/구매 링크/정적 이미지·업로드/통계를 확인하고 실패 시 보존한 이전 코드와 venv를 복원합니다. 현재 코드 전환 자체는 기존 MySQL DB를 변경하지 않습니다.
5. PostgreSQL 전환을 되돌릴 경우 기존 MySQL 호환 소스 버전과 보존한 기존 설정을 함께 복원해야 합니다. 새 코드에 MySQL 설정만 넣으면 작동하지 않습니다. PostgreSQL 전환 후 새로 발생한 주문/가입은 MySQL에 자동 역동기화되지 않으므로 해당 쓰기를 중단하고 별도 정합성 복구를 계획해야 합니다.
6. DB 복원이 필요하면 백업을 새 DB로 복원/검증한 후 DB_NAME 전환과 서비스 재시작을 수행합니다. 기존 DB/사용자 데이터를 임의 삭제하지 않습니다.

참고: [psycopg2 공식 문서](https://www.psycopg.org/docs/usage.html), [PostgreSQL 13 스키마](https://www.postgresql.org/docs/13/ddl-schemas.html).
