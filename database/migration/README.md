# MySQL 데이터 이전

기존 DDL 마이그레이션은 중복 체계를 만들지 않고 `database/migrations/001_sellers_media.sql`을 PostgreSQL 문법으로 유지합니다.

1. 대상 `campaign` 스키마를 비운 새 PostgreSQL 데이터베이스에 `scripts/migrate.py --init`을 관리자 자격으로 실행합니다. 실제 이전에는 `--seed`를 붙이지 않습니다.
2. 원본 MySQL 업무 쓰기를 중단하고 백업합니다. 원본에는 SELECT만 가능한 별도 계정을 사용합니다.
3. `requirements-migration.txt`를 설치하고 `MYSQL_*`와 대상 관리자 `PG*` 환경변수를 설정합니다.
4. `scripts/migrate_mysql_to_postgresql.py --copy`를 실행합니다. 이 도구는 원본을 일관된 READ ONLY 스냅샷으로 읽고, 비어 있는 대상에만 INSERT합니다.
5. 행 수·열별 NULL 수·PK 정렬 기준 전체 값 해시·한글/특수문자·날짜·정확한 소수·v_sale 전 행을 비교합니다. PK/FK/UNIQUE/CHECK는 입력마다 DB가 검증합니다. 시퀀스 다음 값은 `max(MAX(PK)+1, 원본 AUTO_INCREMENT)`이며 실제 상태를 검사합니다.
6. 검증을 모두 통과해야 COMMIT합니다. 중간 오류에는 전체 대상 데이터와 ALTER SEQUENCE RESTART를 롤백합니다. 재실행은 데이터가 존재하면 중단합니다.

지원 원본은 판매자·미디어 변경까지 적용된 8개 테이블입니다. 원본이 7개 테이블인 구형 버전, 추가 열, zero date 또는 잘못된 Boolean은 자동으로 변경하지 않고 중단합니다. 별도 백업/복제본을 변환한 후 해당 복제본을 원본으로 사용하세요. 마이그레이션 도구 자체는 기존 MySQL을 변경하지 않습니다.

이미지 파일·`.local/admin.json`은 DB 외부 자산이므로 별도로 옮겨야 합니다. MySQL의 `utf8mb4_0900_ai_ci`와 PostgreSQL 기본 collation은 완전히 동일하지 않습니다. 대소문자·악센트·Unicode 조합형 동등성은 실제 업무 데이터를 별도로 확인해야 합니다. 고객의 이름+전화번호 중복 판정이 그 차이에 영향을 받을 수 있습니다.

상세 명령과 전환/롤백 순서는 `DEPLOYMENT.md`를 참고하세요.
