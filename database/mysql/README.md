# 전환 이전 MySQL 자료

이 디렉터리는 MySQL 8 스키마·뷰·인덱스·가상 seed·판매자 마이그레이션·집계 쿼리 원본을 보관합니다. 현재 애플리케이션과 PostgreSQL 초기화 도구에서는 실행하지 않습니다.

`local_mysql_legacy.py.txt`는 기존 Windows 전용 관리 도구의 참고 원본입니다. 현재 `scripts/local_mysql.py`는 종료되며 DB 시작·종료·초기화·권한 변경을 수행하지 않습니다. 기존 `.local/mysql-data`, 관리자 파일과 `.env`는 그대로 보존했습니다.

현재 스키마와 운영 절차는 프로젝트 루트의 `MIGRATION_REPORT.md`, `DEPLOYMENT.md`를 참고하세요.
