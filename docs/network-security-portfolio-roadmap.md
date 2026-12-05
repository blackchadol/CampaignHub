# 물리 서버 기반 IT 인프라 및 네트워크 보안 구축

> 부제: 갤럭시북 이온 RHEL 서버와 OPNsense를 활용한 서비스 배포·보안 정책 검증·장애 대응
>
> 목표 직무: 보안 솔루션·방화벽·네트워크 보안 엔지니어 / 연계 역량: Linux 서버 운영
>
> 수정일: 2026-11-25
>
> 일정: **7일 권장, 핵심 실습 38시간 + 환경 문제 해결 예비 6~10시간**
>
> 상태: 실행 계획. 실제 설치·실습 완료 보고서가 아니다.

## 1. 프로젝트 방향과 수정 사항

**갤럭시북 이온을 RHEL 물리 서버로 구축하고, 그 서버의 업무 서비스를 OPNsense로 보호하는 하나의 통합 포트폴리오를 만든다.** CampaignHub는 고객사 업무 시스템을 대신한다. 서버 설치에서 끝내지 않고 접근 정책·IDS/IPS·로그·패킷·장애 복구까지 연결한다.

기존 8주 로드맵은 아래 7일 핵심 과정으로 대체한다. 단기간에 완성할 범위와 이후 확장할 범위를 구분한다.

| 항목 | 이번 계획 |
|---|---|
| 물리 서버 | 갤럭시북 이온 + RHEL 9 계열을 기본안으로 선택 |
| 가상 방화벽 | OPNsense로 통일, pfSense와 병행하지 않음 |
| 업무 서비스 | 기존 Flask·Waitress·CampaignHub 유지 |
| DB | 현재 프로젝트와 호환되는 **MySQL 유지** |
| Python | **Python 3.12 가상환경**을 기본 후보로 선택, 고정 의존성 설치 검증 |
| 호스트 보안 | firewalld와 SELinux enforcing 상태에서 서비스 제공 |
| IDS/IPS | **OPNsense의 Suricata**를 기본 센서로 사용 |
| 저장소 | 별도 실습 디스크의 LVM·파일시스템, RAID 원리 학습 |
| 핵심 결과 | 서버·서비스·망 분리·정책/NAT·탐지·대표 장애 보고서 5건 |
| IPsec VPN | 중요도 유지, 38시간 이후 첫 확장 과제로 편성 |
| 웹 취약점·WAF | 핵심 과정에서 제외, 앱 소스 수정 없음 |

### PostgreSQL로 바꾸지 않는 이유

현재 [README](../README.md), [DB 연결 코드](../app/db.py), [의존성](../requirements.txt)은 Flask·PyMySQL·MySQL을 전제로 한다. PostgreSQL을 설치하는 것만으로 CampaignHub가 동작하지 않는다. 드라이버·SQL·스키마·테스트 변경이 필요한 별도 이관 작업이다.

**이번 목표는 코드 수정 없이 인프라를 완성하는 것이므로 MySQL을 유지한다.** PostgreSQL은 나중에 독립된 학습 DB로 다룰 수 있지만 이번 서비스의 DB로 표기하지 않는다.

### 가장 짧게 완성하는 기준

- **권장:** 7일, 하루 핵심 실습 4~7시간에 예비 시간을 더해 총 44~48시간 확보.
- **5일 집중:** 하루 약 9시간을 확보하고 설치·의존성·가상망 문제가 적을 때 가능.
- **하루 2~3시간:** 같은 범위를 약 2~3주로 진행.
- 38시간은 정상적인 설치·장비 호환을 가정한 계획값이다. 다운로드·설치 대기·예상 밖의 문제로 늘어날 수 있다.
- 38시간 안에 RAID·VLAN·VPN·IPS까지 모두 깊게 검증했다고 약속하지 않는다. 실제 완료·미완료를 구분한다.

이번 파일 수정에서는 애플리케이션 코드나 실행 환경을 변경하지 않는다. 아래 명령과 설정은 향후 RHEL 실습용 예시다.

## 2. 시작 전 준비와 버전 선택

### 2.1 장비·데이터·계정 확인

| 확인 사항 | 확인할 내용 | 첫 행동 |
|---|---|---|
| 이온 사양 | 정확한 모델·CPU·RAM·저장장치·냉각 상태 | 자산표 작성 |
| 기존 자료 | 설치 대상 디스크·파티션·OS·복구 수단 | RHEL 설치 전 백업과 복구 확인 |
| 유선 NIC | 이온과 메인 PC의 유선 포트/USB NIC | RHEL 인식·링크·브리지 확인 |
| 메인 PC | VMware·메모리·디스크 여유 | 작은 VM부터 기동 |
| 물리 연결 | 메인 PC 전용 NIC ↔ 이온 NIC | 전용 케이블 연결 준비 |
| Red Hat 계정 | 공식 ISO·구독 등록·저장소 사용 | 개인 학습용 이용 조건 확인 |
| 업무 기준선 | 테스트 로그인·구매·주문 확인 | 개발 완료 사본과 가상 데이터 고정 |

메인 PC 자원이 부족하면 관리·USER·외부 VM을 모두 동시에 켜지 않고 순차 검수한다. 장비 구매부터 하기보다 현재 장비로 최소 경로를 먼저 검증한다.

### 2.2 RHEL·Python·MySQL

단기 실습에서는 **Python 3.12를 제공하는, 현재 업데이트 가능한 RHEL 9 마이너 릴리스**를 우선 검토한다. RHEL 10을 선택해도 되지만 CPU 요구사항·NIC·저장소·패키지 조합을 별도로 확인한다. 최신 메이저보다 실제 장비에서 안정적으로 설치되는 구성을 고정하는 것이 우선이다.

RHEL 9 기본 Python은 3.9이며 Python 3.12 패키지는 9.4부터 제공된다. 현재 설치된 Pillow 13.0.0 메타데이터는 Python 3.11 이상을 요구한다. 따라서 기본 Python만 사용하는 계획은 맞지 않는다. 시스템 Python을 바꾸지 말고 Python 3.12 가상환경을 쓴다. [Red Hat Python 문서](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/installing_and_using_dynamic_programming_languages/assembly_installing-and-using-python_installing-and-using-dynamic-programming-languages)를 참고한다.

RHEL 9는 MySQL 8.0을 제공하며 9.6부터 8.4 스트림도 제공한다. 프로젝트 README의 조건은 MySQL 8.0.16 이상이다. 기존 Windows 확인 환경과 맞추려면 8.4를 우선 검토하되 저장소·정책을 확인하고 한 버전만 선택한다. [Red Hat MySQL 문서](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_using_database_servers/assembly_using-mysql_configuring-and-using-database-servers)를 기준으로 설치한다.

개인 학습용 Red Hat Developer Subscription은 계정·현재 약관에 맞게 이용한다. 유료 고객 지원 환경이라고 표현하지 않는다. [공식 안내](https://developers.redhat.com/articles/faqs-no-cost-red-hat-enterprise-linux?source=sso)를 설치 전에 확인한다.

**버전표에 남길 것:** RHEL 마이너·커널·Python·MySQL·Nginx·OPNsense·Suricata·VMware·NIC/드라이버. 갤럭시북 이온의 정확한 모델과 RHEL 인증·호환성은 이번 문서 작성에서 검증하지 않았다.

## 3. 방화벽을 실제 경로에 배치하는 구성

### 3.1 최종 구성도

~~~text
[메인 PC: Windows / VMware / Wireshark]

 외부 검증 VM                  관리 VM                   내부 사용자 VM
 172.20.10.10                192.168.10.10               192.168.20.10
       |                           |                           |
 VMnet2 Host-only             VMnet4 Host-only             VMnet5 Host-only
       |                           |                           |
     WAN                         ADMIN                        USER
 172.20.10.1                 192.168.10.1                192.168.20.1
       +--------------------[ OPNsense VM ]--------------------+
                                   |
                                  DMZ
                            192.168.50.1
                                   |
                   VMnet3 → 전용 물리 유선 NIC에 브리지
                                   |
                              유선 케이블
                                   |
                  [갤럭시북 이온: RHEL 물리 서버]
                  192.168.50.10 / GW 192.168.50.1
                                   |
                 firewalld → Nginx HTTPS :443
                                   |
                  Waitress / CampaignHub 127.0.0.1:5000
                                   |
                       MySQL 127.0.0.1:3306
                  SELinux enforcing / systemd / journal

              Suricata 센서: OPNsense의 DMZ측 경로
~~~

외부 VM은 Kali 또는 가벼운 Ubuntu 중 하나면 충분하다. 도구를 많이 쓰는 것이 목표가 아니므로 이미 설치된 배포판을 우선 활용한다. 관리·USER는 작은 Linux VM으로 구성한다.

처음에는 **외부 VM → OPNsense → 이온**만 만든다. 이후 ADMIN·USER를 추가한다. 임시 관리 VM을 DMZ에 두었다면 ADMIN 완성 후 제거한다.

### 3.2 주소 계획

| 망 | 대역 | 게이트웨이 | 대표 호스트 |
|---|---|---|---|
| 모의 외부 | 172.20.10.0/24 | OPNsense .1 | 검증 VM .10 |
| ADMIN | 192.168.10.0/24 | OPNsense .1 | 관리 VM .10 |
| USER | 192.168.20.0/24 | OPNsense .1 | 사용자 VM .10 |
| DMZ | 192.168.50.0/24 | OPNsense .1 | RHEL 이온 .10 |

주소와 VMnet 번호는 예시다. 가정·학교·기존 VPN 대역과 겹치면 수정한다.

Linux DB 포트는 3306을 기본 후보로 두고 프로젝트 환경변수 DB_PORT를 실제 포트와 맞춘다. Windows의 3307을 서버에서도 쓴다고 가정하지 않는다. MySQL의 추가 리스너도 확인한다.

### 3.3 우회 경로를 막는 방법

1. 실습 Host-only의 VMware DHCP를 끄고 고정 IP를 쓴다. 불필요한 호스트 가상 어댑터 연결도 해제한다.
2. VMnet3은 자동 브리지가 아니라 이온과 연결한 전용 유선 NIC로 지정한다.
3. 이온 Wi-Fi·추가 게이트웨이·Windows ICS·VM의 추가 NAT NIC가 경로를 우회하지 않는지 확인한다.
4. 공유기/인터넷은 설치·다운로드용 정비 연결로 구분한다. 보안 검증 전 제거하고 라우팅표를 저장한다.
5. 사설 주소의 모의 WAN에서는 private-network/bogon 차단 영향을 확인한다. 실제 인터넷 WAN 설정과 혼동하지 않는다.
6. OPNsense UI는 ADMIN 접근으로 제한하고 업무 443과 구별되는 관리 포트, 예를 들어 8443을 사용한다. 실제 listen 설정·접근 결과를 확인한다.
7. 콘솔·관리 경로를 검증한 뒤 기본 광범위 LAN 허용과 anti-lockout 영향을 정리한다.
8. 기본 과정은 IPv4다. IPv6 주소·경로·리스너에 의한 우회도 점검하되 IPv6 전체 보안을 검증했다고 쓰지 않는다.

둘을 같은 공유기에 연결해 접속하는 것만으로 OPNsense 경유가 보장되지는 않는다. **서버 게이트웨이와 방화벽 유입/DMZ 양측 캡처로 실제 경유를 확인한다.**

VMnet 분리는 별도 가상 L2 구간의 망 분리다. 실제 802.1Q를 구성하지 않았다면 VLAN이라고 쓰지 않는다. DMZ도 이름이 아니라 다른 망과의 정책 차이로 입증한다.

## 4. 핵심 커리큘럼과 일별 일정

### 4.1 전체 38시간

| Phase | 주요 내용 | 시간 | 최소 산출물 |
|---|---|---:|---|
| 01 | 하드웨어·부팅 구조 | 1h | 자산표·부팅 경로 |
| 02 | RHEL 설치·초기 환경 | 2h | 설치 기록·저장소·버전 |
| 03 | Linux 사용자·권한·systemd | 2h | 계정/권한·서비스 점검표 |
| 04 | 하드웨어 상태·성능 기준선 | 2h | CPU/RAM/디스크·NIC 상태 |
| 05 | 파일시스템·LVM·RAID 개념 | 3h | 별도 LV 생성/확장 증거 |
| 06 | 네트워크·SSH | 2h | IP/경로·키 인증·진단 |
| 07 | Nginx·MySQL | 2h | 루프백 DB·서비스 상태 |
| 08 | CampaignHub 배포 | 3h | HTTPS 업무·자동 기동 |
| 09 | firewalld·SELinux | 3h | 출발지 정책·AVC 분석 |
| 10 | OPNsense 구축 | 3h | 인터페이스/VMnet·통과 증거 |
| 11 | 정책·NAT·DMZ | 4h | 정책표·변환·허용/차단 |
| 12 | Suricata IDS/IPS | 3h | SID·alert/drop·한계 |
| 13 | 로그·패킷 분석 | 2h | 요청별 구간 타임라인 |
| 14 | 장애 재현·트러블슈팅 | 3h | 대표 장애 5건 완성 |
| 15 | 포트폴리오 문서화 | 3h | 최종 보고서·시연 |
| 합계 | 핵심 실습·검증·기록 포함 | **38h** | 환경 대응 6~10h 별도 |

Phase 14는 앞 단계에서 수집한 장애 증거를 재검증·정리하는 시간이다. 마지막 3시간에 5건을 처음부터 전부 만드는 일정이 아니다. RAID 실제 재구축·IPsec·별도 라우터·VLAN·WAF는 38시간에 포함하지 않는다.

### 4.2 권장 7일안

| 날짜 | 범위 | 핵심 시간 | 완료 조건 |
|---|---|---:|---|
| 1일 | 01~03 | 5h | RHEL 부팅·저장소·계정·서비스 |
| 2일 | 04~06 | 7h | 상태 기준선·별도 LVM·SSH |
| 3일 | 07~08 | 5h | 기존 코드로 업무·HTTPS·자동 기동 |
| 4일 | 09~10 | 6h | 호스트 보안 유지·OPNsense 실제 경유 |
| 5일 | 11 | 4h | 외부 HTTPS·ADMIN SSH 허용·USER SSH 차단 |
| 6일 | 12~13 | 5h | 탐지·가능한 차단·패킷/로그 연결 |
| 7일 | 14~15 | 6h | 장애 5건·최종 검수·보고서·시연 |

하루 약 1시간의 예비 시간을 추가한다. 첫날 설치만 끝나도 실패가 아니다. 원인·해결 기록을 남기고 확장 범위를 늘리지 않는다.

### 4.3 5일 집중안

| 날짜 | 범위 | 핵심 시간 |
|---|---|---:|
| 1일 | 01~04 | 7h |
| 2일 | 05~07 | 7h |
| 3일 | 08~10 | 9h |
| 4일 | 11~13 | 9h |
| 5일 | 14~15 | 6h |

여기에 예비 시간을 더해야 한다. 특히 3~4일차가 길어 7일안을 우선 권장한다. 수면을 줄여 맞추기보다 확장 과제를 뒤로 둔다.

## 5. 매 Phase에서 사용할 학습 방식

| 순서 | 항목 | 남길 질문 |
|---|---|---|
| 1 | 개념 이해 | 무슨 문제를 해결하는가? |
| 2 | 동작 원리 | 주소·권한·프로세스·상태가 어떻게 처리되는가? |
| 3 | 실무 활용 | 고객 인프라에서 언제 쓰는가? |
| 4 | 직접 실습 | 어떤 명령·설정·GUI를 적용했는가? |
| 5 | 명령 분석 | 옵션·인자·적용 대상·영구성은 무엇인가? |
| 6 | 결과 검증 | 정상/실패 조건을 무엇으로 판정하는가? |
| 7 | 장애 재현 | 한 설정 변경으로 무엇을 재현했는가? |
| 8 | 트러블슈팅 | 로그·패킷으로 어떻게 원인을 좁히고 복구했는가? |
| 9 | 면접 대비 | 원리·선택 이유·한계를 내 말로 설명할 수 있는가? |
| 10 | 기록 | 구성도·결과·증거·배운 점을 어디에 남겼는가? |

모든 단계에 억지로 장애를 만들 필요는 없다. 아래 지정된 5건은 해당 단계에서 수집하고, 하드웨어·OS 단계는 상태 확인과 진단 질문으로 학습한다.

## 6. Phase별 상세 실행 가이드

### Phase 01. 하드웨어와 부팅 구조 — 1시간

**개념·원리·실무:** 노트북도 CPU/RAM/스토리지/NIC 위에서 서버 OS와 서비스를 실행한다. UEFI → 부트로더 → 커널/initramfs → systemd → 서비스 순서를 이해한다. BMC·ECC·이중전원·핫스왑 같은 기업용 서버 기능을 경험했다고 표현하지 않는다.

**직접 실습:** 모델·CPU·RAM·SSD·NIC·UEFI 부팅 방식·Secure Boot 상태·설치 디스크를 기록한다. 부팅 문제를 해결하기 위해 펌웨어 옵션을 일괄 변경하지 말고 이전 값과 이유를 남긴다.

~~~bash
lscpu
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL
free -h
~~~

**옵션:** lsblk의 -o는 표시 열 선택, TYPE은 계층 종류, MOUNTPOINTS는 사용 위치다. free의 -h는 읽기 쉬운 단위다.

**검증·장애 진단:** SSD와 설치 USB를 구분하고 부팅 경로를 그린다. USB가 안 보이면 이미지 기록 방식·부팅 모드·장치 인식을 확인한다.

**면접/기록:** “노트북 서버와 랙 서버의 차이는?”에 답하고 01-hardware.md에 자산표·한계를 남긴다.

### Phase 02. RHEL 설치와 초기 구성 — 2시간

**개념·원리·실무:** 배포판·마이너·커널·저장소·구독의 관계를 이해한다. 부팅 성공과 유지보수 가능한 상태는 다르다.

**직접 실습:** 공식 ISO의 체크섬을 확인하고 설치 USB를 만든다. 백업을 확인한 후 Minimal Install 등 필요한 서버 구성을 설치한다. 호스트명·시간대·관리 계정·저장소를 설정한다. firewalld와 SELinux는 유지한다.

~~~bash
cat /etc/redhat-release
uname -r
hostnamectl
timedatectl
sudo subscription-manager identity
sudo dnf repolist
~~~

**옵션:** uname -r는 제품명이 아닌 커널 릴리스다. repolist는 사용 가능한 저장소 목록이다. 구독 인증 비밀번호를 명령 인자나 보고서에 남기지 않는다.

**검증·장애 진단:** 재부팅·NIC·저장소 접근을 확인한다. 저장소 오류는 DNS·시간·네트워크·계정/구독을 분리해 확인한다.

**면접/기록:** “설치 후 시간과 저장소부터 확인하는 이유는?”을 설명하고 02-rhel-install.md에 설치 선택·버전·결과를 남긴다.

### Phase 03. 사용자·권한·systemd — 2시간

**개념·원리·실무:** UID/GID·파일 모드·sudo·프로세스·서비스를 구분한다. enable은 부팅 시 시작 설정이고 start는 현재 실행이다.

**직접 실습:** 관리 계정은 필요한 sudo 권한으로 사용하고 앱은 별도 campaignhub 서비스 계정으로 실행하도록 설계한다. 환경 파일·인증 파일·업로드 경로의 읽기/쓰기 주체를 구분한다.

~~~bash
id
sudo -l
ps -ef
systemctl is-active sshd
systemctl is-enabled sshd
journalctl -u sshd -b --no-pager -n 30
~~~

**옵션:** journalctl의 -u는 unit, -b는 현재 부팅, -n 30은 최근 30줄이다. chmod 777 대신 필요한 주체와 권한을 정한다.

**검증·장애 진단:** 파일 접근 실패를 소유권·모드·상위 디렉터리 탐색 권한으로 나눠 확인한다. 이 진단을 이후 앱 기동 장애에 연결한다.

**면접/기록:** “서비스가 active인데 웹은 실패할 수 있는가?”, “enable과 start 차이는?”을 답하고 03-users-systemd.md에 권한표를 남긴다.

### Phase 04. 상태 점검과 성능 기준선 — 2시간

**개념·원리·실무:** CPU 사용률·load average·가용 메모리·디스크 대기·NIC 오류를 구분한다. 문제를 판단하려면 정상 상태 기록이 있어야 한다.

**직접 실습:** 유휴 상태와 정상 HTTPS 처리 중 상태를 기록한다. 필요한 경우 sysstat·smartmontools·ethtool을 설치한다. SMART 지원 범위는 장치·USB 연결에 따라 다르다.

~~~bash
uptime
vmstat 1 5
iostat -xz 1 5
df -hT
ip -s link
~~~

**옵션:** vmstat 1 5는 1초 간격 5회이며 최초 출력은 부팅 이후 통계가 섞일 수 있다. iostat -x는 확장 지표, -z는 활동 없는 장치 생략이다.

**검증·장애 진단:** 날짜·부하·표본·냉각·전원·절전 상태를 함께 기록한다. 단일 지표로 하드웨어 고장을 단정하지 않는다. 원시 디스크 쓰기 벤치마크·무제한 스트레스는 제외한다.

**면접/기록:** “메모리 사용량이 높으면 무조건 부족한가?”를 답하고 04-baseline.md에 수치와 해석을 남긴다.

### Phase 05. 파일시스템·LVM·RAID — 3시간

**개념·원리·실무:** 디스크 → 파티션 → PV → VG → LV → 파일시스템 → 마운트 관계를 이해한다. LVM은 용량 관리, RAID는 중복/성능 구성이며 백업을 대체하지 않는다.

**직접 실습:** **별도 작은 RHEL 실습 VM의 추가 가상 디스크**를 우선 사용한다. 이온의 OS/업무 디스크를 재파티션하지 않는다. 분리된 디스크를 준비하지 못하면 조회·설계까지만 하고 생성/확장은 미수행으로 표시한다.

1. 빈 데이터 디스크를 크기·모델·마운트 여부로 식별한다.
2. 해당 디스크에서 PV/VG/LV와 작은 XFS 또는 ext4를 만든다.
3. 마운트·파일 저장 후 LV와 파일시스템을 확장한다.
4. UUID 기반 마운트와 테스트 VM 재부팅 후 유지 여부를 확인한다.
5. RAID 0/1/5/10의 디스크 수·장애 허용·용량을 비교한다.

~~~bash
lsblk -f
sudo pvs
sudo vgs
sudo lvs
findmnt
df -hT
~~~

**옵션·원리:** pvs/vgs/lvs는 서로 다른 계층이다. LV 크기와 파일시스템 크기는 별개다. XFS는 확장이 가능하지만 축소는 지원하지 않는다. 식별하지 않은 장치에 pvcreate·mkfs를 실행하지 않는다.

**검증·장애 진단:** 확장 전후 LV·파일시스템·파일 내용을 각각 비교한다. 실제 RAID1 멤버 장애·교체·재동기화는 **추가 2~3시간**으로 둔다. 같은 SSD 위 가상 디스크 RAID는 물리 디스크 장애 내성을 입증하지 않는다.

**면접/기록:** “RAID1인데 왜 백업이 필요한가?”, “LV 확장 후 df가 그대로면?”을 답하고 05-storage.md에 실행 위치·계층도·한계를 남긴다. [Red Hat LVM](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/configuring_and_managing_logical_volumes/index)을 참고한다.

### Phase 06. 네트워크와 SSH — 2시간

**개념·원리·실무:** 주소/마스크·ARP·게이트웨이·라우팅·TCP·SSH 키 인증을 연결한다. SSH의 전송 암호화·서버 신원 확인·사용자 인증을 구분하고 authorized_keys와 known_hosts의 역할을 설명한다.

**직접 실습:** NetworkManager 프로파일로 실제 NIC를 설정한다. OPNsense 완성 전에는 콘솔/임시 격리 관리 구간에서 확인하고 Phase 10 이후 최종 ADMIN 경유를 재검수한다.

~~~bash
nmcli device status
nmcli connection show
ip -br addr
ip route
ip route get 192.168.10.10
sudo ss -lntp
sudo sshd -t
# 관리 Linux 클라이언트에서 새 실습 키를 사용
ssh -vv labadmin@192.168.50.10
~~~

**옵션:** route get은 특정 목적지의 선택 경로, ss -lntp는 리스닝·숫자·TCP·프로세스 표시다. sshd -t는 설정 검사, ssh -vv는 진단 출력이다. 개인키는 공유하지 않는다.

**검증·장애 진단:** 호스트 키 지문·키 인증을 확인하고 새 세션으로 시험한 뒤 비밀번호/root 원격 로그인 제한을 적용한다. 네트워크 변경은 이온 콘솔을 확보한 상태에서 한다. timeout·RST·인증 실패를 구분한다.

**면접/기록:** “공개키 인증에서도 서버 신원 확인이 필요한 이유는?”을 답하고 06-network-ssh.md에 경로·인증·임시 경로 제거를 기록한다.

### Phase 07. Nginx와 MySQL — 2시간

**개념·원리·실무:** Nginx는 외부 TLS·프록시를, MySQL은 로컬 업무 데이터를 담당한다. DB root·스키마 적용 계정·업무 계정은 용도가 다르다.

**직접 실습:** RHEL에서 Nginx와 선택한 MySQL 버전을 설치한다. DB를 루프백에 바인딩하고 새 실습 DB·최소 권한 앱 계정을 만든다.

~~~bash
sudo dnf install nginx
# MySQL 8.0 선택 예. 8.4 선택 시 공식 모듈 설치 절차 사용
sudo dnf install mysql-server
sudo systemctl enable --now mysqld nginx
sudo nginx -t
sudo ss -lntp
~~~

**옵션:** enable --now는 자동 시작과 현재 시작을 함께 수행한다. nginx -t는 upstream 앱 정상 여부까지 검사하지 않는다. DB 비밀번호를 명령 인자에 적지 않는다.

**검증·장애 진단:** MySQL 버전·리스너·추가 포트·앱 권한을 확인한다. TCP 연결·DB 인증·스키마 오류를 분리한다.

**면접/기록:** “DB를 외부 비공개로 두고 앱에서 쓰려면?”을 설명하고 07-nginx-mysql.md에 버전·바인딩·권한을 남긴다.

### Phase 08. CampaignHub 배포와 자동 기동 — 3시간

**개념·원리·실무:** 코드·사용자·작업 경로·환경변수·DB·서비스의 관계를 이해한다. 실행 성공은 실제 업무와 재부팅 유지로 판정한다.

**직접 실습 순서**

1. 예를 들어 /opt/campaignhub에 실습 사본을 배포한다. 기존 Windows 가상환경·DB 원본·인증 파일·실제 고객 데이터는 복사하지 않는다.
2. Python 3.12 가상환경과 기존 고정 의존성을 설치한다. 실패 시 Python·wheel·저장소를 확인하고 코드를 바꿔 우회하지 않는다.
3. 새 DB에 [README](../README.md)의 SQL·마이그레이션 순서를 적용한다. 초기화 SQL은 새 실습 DB에서만 사용한다.
4. 실습용 환경 파일에 실제 DB host/port/name/user/password·새 SECRET_KEY·COOKIE_SECURE=1을 설정하고 파일 접근을 제한한다.
5. 새 사본에서 기존 관리자 생성 도구로 실습 관리자만 만든다. 기존 운영 계정은 변경하지 않는다.
6. 기존 scripts/serve.py를 systemd에서 실행한다. 앱은 127.0.0.1:5000을 유지한다.
7. Nginx HTTPS → 로컬 앱을 구성하고 실습 CA·인증서 이름/SAN·클라이언트 신뢰를 맞춘다.
8. 홈·로그인·유효 캠페인 구매·주문 확인·정상 이미지 등록을 검수한다.
9. 재부팅 후 MySQL·앱·Nginx·업무가 유지되는지 확인한다.

~~~bash
# 실습 사본에서 서비스 실행 계정으로 수행
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check

# 서비스 등록 후 진단 예
systemctl status campaignhub
journalctl -u campaignhub -b --no-pager -n 50
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:5000/
~~~

**systemd 기록 항목:** User·Group·WorkingDirectory·절대 경로 ExecStart·환경 파일·Restart 정책·시작 순서·필요 쓰기 경로. dotenv와 systemd EnvironmentFile은 파서가 다르므로 같은 파일을 읽게 하면 형식을 검증한다. mysqld 이후 시작 설정만으로 DB 준비 완료가 보장되지는 않는다.

**옵션·검증:** python -m pip는 해당 인터프리터의 pip다. pip check는 의존성 충돌 검사이며 업무 검수가 아니다. 기존 Windows DB/테스트 스크립트는 .local·3307 등의 전제가 있어 Linux 성공을 가정하지 않는다.

**장애 분석:** unit 작업 경로 오류를 재현하고 journal·리스너·로컬 GET·Nginx upstream으로 좁힌다. PUBLIC_BASE_URL은 실제 주소와 일치할 때만 설정한다. 캠페인 기간·계약 상태가 유효한 가상 데이터를 준비한다.

기존 [실행 스크립트](../scripts/serve.py)의 로컬 프록시 신뢰 설정을 활용하고 ProxyFix를 무조건 추가하지 않는다. 실제 클라이언트 IP·HTTPS 판정·Secure 쿠키로 검수한다.

**면접/기록:** “터미널에서는 되는데 systemd에서 실패하는 이유는?”을 답하고 08-deployment.md에 업무 기준선·자동 기동·장애를 기록한다.

### Phase 09. firewalld와 SELinux — 3시간

**개념·원리·실무:** OPNsense는 망 간 접근, firewalld는 서버 유입, SELinux는 프로세스/자원 접근을 통제한다. DAC·네트워크 차단·SELinux 거절을 구분한다.

**직접 실습:** 활성 zone·NIC·NetworkManager 프로파일을 확인한다. HTTPS는 필요한 출발지, SSH는 지정 관리 VM만 허용한다. 광범위 SSH 서비스 허용이 출발지 제한을 무력화하지 않는지 확인한다. runtime 시험 뒤 permanent 반영·reload 후 재검수한다.

~~~bash
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --zone=<실제_ZONE> --list-all
getenforce
ps -eZ
ls -Z /var/www/html
getsebool httpd_can_network_connect
sudo ausearch -m AVC,USER_AVC -ts recent
~~~

**SELinux 실습:** Nginx 프록시에 필요한 httpd_can_network_connect의 목적·기존 값을 확인하고 필요한 경우 영구 적용한다. 테스트 정적 파일의 부적절한 문맥을 재현해 AVC·HTTP 실패를 확인하고 올바른 semanage fcontext 매핑·restorecon으로 복구한다. 앱 전체를 쓰기 허용 웹 타입으로 바꾸지 않는다.

**옵션:** --permanent는 runtime과 다른 영구 설정 대상이다. ausearch -m은 메시지 유형, -ts recent는 최근 범위다. restorecon은 영구 매핑을 적용한다. setenforce 0·audit2allow 자동 생성으로 덮지 않는다.

**검증·장애 분석:** firewalld HTTPS 누락과 SELinux 정적 파일 거절을 별도 사례로 남긴다. SELinux enforcing이 Python 앱 전용 confinement를 의미하지는 않으므로 실제 프로세스 도메인을 기록한다.

**면접/기록:** “chmod로 해결되지 않는 이유?”, “네트워크 방화벽이 있어도 호스트 방화벽이 필요한가?”를 답하고 09-host-security.md에 정책·AVC·복구를 남긴다. [firewalld](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/configuring_firewalls_and_packet_filters/index), [SELinux](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/using_selinux/index), [Nginx](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/deploying_web_servers_and_reverse_proxies/index)를 참고한다.

### Phase 10. OPNsense 구축 — 3시간

**개념·원리·실무:** 가상 방화벽도 실제 패킷 경로에 있어야 통제한다. NIC·MAC·VMnet이 틀리면 정책만 바꿔 해결되지 않는다.

**직접 실습:** WAN·ADMIN·USER·DMZ NIC를 매핑한다. RAM 2~4GB를 출발값으로 실제 사용량에 맞춘다. ADMIN 관리 경로·DMZ 전용 브리지·이온 게이트웨이를 확인한다.

**GUI 분석:** 인터페이스명·MAC·VMnet·IP를 표로 대응시킨다. GUI 메뉴는 설치 버전의 실제 화면으로 기록한다.

**검증·장애 진단:** 목적을 적은 임시 ICMP/HTTPS 허용으로 경유를 입증하고 제거한다. 관리 VM과 이온을 같은 DMZ에 두어 SSH가 직접 통신하게 하지 않는다. 브리지 NIC 오류·게이트웨이 오류를 분리한다.

**면접/기록:** “VMware NAT와 방화벽 DNAT의 차이?”를 설명하고 10-opnsense-build.md에 매핑·경로·백업을 남긴다.

### Phase 11. 정책·NAT·DMZ — 4시간

**개념·원리·실무:** NAT는 주소 변환, 필터는 접근 제어다. stateful 처리는 기존 연결 상태를 유지하므로 규칙 변경과 기존 연결 결과가 다를 수 있다.

**직접 실습:** 다음 정책표를 alias·유입 인터페이스별로 구현한다. WAN TCP 443만 RHEL 443으로 DNAT하고 연계 필터를 확인한다. ADMIN·USER는 서버 사설 주소로 접속해 hairpin NAT는 제외한다.

**옵션·GUI 분석:** 출발지 포트는 일반적으로 임의 포트다. 순서·quick·Floating/그룹·자동 규칙을 확인한다. NAT의 Pass로 필터 검토를 우회하지 않도록 생성 규칙까지 확인한다. [OPNsense 규칙](https://docs.opnsense.org/manual/firewall.html), [DNAT 설명](https://docs.opnsense.org/manual/how-tos/nat_reflection.html)을 참고한다.

**검증·장애 분석:** WAN/DMZ 캡처로 변환 전후 주소·포트·서버 응답을 비교한다. 잘못된 DNAT 포트를 재현·복구하고 기존 state와 새 연결도 비교한다. 전체 state를 일괄 삭제하지 않고 실습 연결만 다룬다.

**면접/기록:** “차단했는데 왜 연결이 유지되는가?”, “서버 GW가 다르면?”을 답하고 11-policy-nat.md에 변환 흐름·차단 근거를 남긴다.

### Phase 12. Suricata IDS/IPS — 3시간

**개념·원리·실무:** IDS는 탐지·경고, IPS는 실제 경로에서 차단까지 수행한다. SID·action·센서 위치·평문/암호화 조건을 함께 확인한다.

**직접 실습:** RHEL에 두 번째 센서를 더하지 않고 OPNsense DMZ 센서로 시작한다. HOME_NET·실제 보이는 주소·버전·NIC·캡처 모드·활성 규칙을 기록한다. 무해한 식별자/공식 테스트 규칙으로 경고를 확인한 뒤 지원 IPS 모드·drop으로 동일 요청을 비교한다.

**테스트 경로:** 평문 URI 검사라면 별도 Nginx listener·임시 네트워크/호스트 허용을 만든다. 로그인·주문 데이터는 보내지 않고 끝나면 제거한다. 앱에 취약한 코드를 추가하지 않는다.

**모드 분석:** 공식 문서는 IDS PCAP·Netmap IPS·Divert IPS를 설명한다. 설치 버전의 실제 지원을 확인한다. Netmap은 NIC·offloading 조건, Divert는 전달 규칙이 필요하다. 모드와 drop action을 각각 검수한다. [OPNsense IDS/IPS](https://docs.opnsense.org/manual/ips.html)를 참고한다.

**검증·장애 분석:** 경고만으로 차단 성공이라 하지 않는다. 요청·drop·서버 도달 여부로 입증한다. 호환성이 1시간 이상 막히면 IDS 성공·실패 로그·제약을 남기고 핵심 검수를 먼저 끝낸다. IPS는 미완료로 표시한다.

TLS는 Nginx에서 종료되므로 OPNsense가 HTTPS 본문을 직접 검사했다고 쓰지 않는다. 식별자 탐지는 제품 동작 검증이지 실제 침해 탐지 실적이 아니다. 넓은 실습 규칙이 정상 요청을 오탐하면 조건을 좁히고 탐지 유지·정상 복구를 함께 확인한다.

**면접/기록:** “탐지하지만 차단하지 않는 이유?”, “HTTPS에서 무엇을 볼 수 있는가?”를 답하고 12-ids-ips.md에 SID·모드·한계를 남긴다.

### Phase 13. 로그와 패킷 — 2시간

**개념·원리·실무:** 장비마다 다른 지점을 기록한다. 시각·5-tuple·규칙 ID를 맞춰 한 요청을 연결한다.

**직접 실습:** 같은 요청에 대해 필터/state·OPNsense 양측 캡처·RHEL tcpdump·Nginx access/error·앱 journal·필요한 AVC를 비교한다. 모든 장비가 동일 request ID를 자동 공유한다고 가정하지 않는다.

~~~bash
sudo tcpdump -ni <DMZ_NIC> -s 0 -w TS04-server.pcap 'host 172.20.10.10 and tcp'
sudo journalctl -u nginx -u campaignhub --since "10 minutes ago"
sudo tail -n 30 /var/log/nginx/error.log
~~~

**옵션:** tcpdump -n은 이름 해석 생략, -i는 NIC, -s 0은 전체 길이, -w는 저장이다. 마지막 필터로 대상을 좁힌다. 전체 길이 캡처에 민감 정보가 들어갈 수 있으므로 가상 데이터만 쓰고 원본은 비공개로 둔다.

**검증·장애 분석:** SYN 도달 구간·SYN-ACK/RST 발생점·TLS/HTTP 오류를 구분한다. 방화벽·리스너·SELinux·인증서·앱 문제의 증거가 달라야 한다.

**면접/기록:** “접속 실패를 첫 5분에 어떻게 좁히는가?”를 답하고 13-request-timeline.md에 마지막 정상/첫 비정상 지점을 남긴다.

### Phase 14. 장애 대응 — 3시간

**개념·원리·실무:** 가설 → 관측 → 원인 → 최소 변경 → 재검증으로 해결한다. 여러 설정을 한꺼번에 바꾸면 원인을 입증하기 어렵다.

**직접 실습:** 아래 필수 5건을 앞 단계 자료와 연결한다. 정상 기준선·설정 백업·콘솔을 확보하고 실습 사본만 변경한다. 마지막에는 증거 누락을 보완한다.

**분석:** 오류 문구·종료 코드·변경 전후를 기록한다. reload/restart·저장/적용·runtime/permanent 차이를 설명한다.

**검증:** 실패 요청 성공뿐 아니라 구매·관리 SSH·USER SSH 차단·DB 비노출을 다시 본다. 복구 완료는 회귀 검수 완료 시각이다.

**면접/기록:** 고객에게 영향·원인·조치·재발 방지를 설명하는 형식으로 5건을 완성한다.

### Phase 15. 문서화와 시연 — 3시간

**개념·원리·실무:** 실제 수행·계획·미완료를 구분해 다른 엔지니어가 검토할 수 있게 만든다. 설치 화면보다 정책 판단·원인 분석을 중심에 둔다.

**직접 실습:** README·구성도·정책표·검수표·장애·백업/복구를 연결한다. 공개 자료의 비밀번호·Cookie·개인정보를 제거하고 5~7분 시연을 만든다.

**검증:** 실제 시간·버전·검수·보류 항목을 적는다. 문서만 보고 재현/복구 순서를 따라갈 수 있는지 확인한다. 근거 없는 보안 100%·고객사 구축 경력·상용 장비 운용 표현을 쓰지 않는다.

**면접/기록:** “다시 하면 무엇을 바꿀 것인가?”를 설계·운영 근거로 답한다.

## 7. 고객 요구사항과 정책표

| ID | 요구사항 | 적용 | 검수 |
|---|---|---|---|
| R01 | 외부는 HTTPS 업무만 사용 | DNAT/필터·firewalld | 외부 구매 성공·관리/DB/앱 비노출 |
| R02 | SSH는 지정 관리자만 | ADMIN 정책·호스트·SSH 인증 | ADMIN 성공·USER/외부 실패 |
| R03 | 사용자·관리·서버망 분리 | L2·서브넷·인터페이스 | 실제 경유·정책 차이 |
| R04 | 앱/DB 직접 비공개 | 루프백·계정·NAT 제외 | 리스너와 외부 결과 |
| R05 | SELinux 유지 | enforcing·문맥·boolean | AVC 분석·업무 정상 |
| R06 | 테스트 탐지·지원 차단 | Suricata | SID·모드·action·결과 |
| R07 | 변경 후 업무·복구 유지 | systemd·백업·검수 | 재부팅·원복·업무 |

### OPNsense 유입 위치 기준

| 유입 | 출발지 | 목적지·서비스 | 정책 |
|---|---|---|---|
| WAN | 외부 검증 VM | DNAT 후 RHEL TCP 443 | 허용·검수 로그 |
| WAN | 외부망 | 내부망 SSH·DB·앱·관리 UI | 차단 |
| ADMIN | 관리 VM .10 | RHEL TCP 22/443 | 허용 |
| ADMIN | 관리 VM .10 | OPNsense ADMIN 관리 포트 | 허용 |
| USER | 사용자망 | RHEL TCP 443 | 허용 |
| USER | 사용자망 | ADMIN·RHEL SSH/DB·관리 UI | 차단·로그 |
| DMZ | RHEL | 타 내부망으로 시작하는 불필요한 신규 통신 | 기본 차단 |
| 각 구간 | 나머지 | 명시 허용 없는 신규 통신 | 기본 차단 |

응답은 stateful 처리로 확인한다. 역방향 any-any를 추가하지 않는다. DNS/NTP/업데이트가 필요하면 지정 대상·목적·유효 기간을 적은 정비 예외로 둔다.

firewalld는 HTTPS와 관리 VM의 SSH만 허용한다. DNAT 후에도 서버에 보이는 출발지 주소를 확인한다. 임의 SNAT를 추가해 모든 요청이 방화벽 주소로 보이면 출발지 검수의 전제가 달라진다.

**차단 주체:** NAT 없음·OPNsense·firewalld·리스너 없음·SELinux·앱 거절은 다르다. DB 루프백으로 인한 실패만으로 방화벽 DB 차단을 입증하지 않는다.

## 8. 필수 장애 5건과 후속 사례

| ID | 정상 기준선 후 주입 오류 | 증거 | 복구·회귀 |
|---|---|---|---|
| TS01 | 실습 unit의 WorkingDirectory/실행 경로 중 하나만 잘못 설정 | unit·journal·리스너·upstream | 이전 unit·daemon-reload·재시작·업무 |
| TS02 | firewalld HTTPS runtime 허용 제거 | 네트워크 허용·서버 도착·zone·로컬 GET | 해당 허용 복구·HTTPS·SSH 제한 유지 |
| TS03 | 테스트 정적 파일에 부적절한 SELinux 문맥 | enforcing·문맥·AVC·HTTP 실패 | 영구 매핑·restorecon·정상 GET |
| TS04 | DNAT 목표 포트를 비리스닝 포트로 변경 | WAN/DMZ 주소·포트·서버 리스너 | 포트 복구·HTTPS·금지 포트 유지 |
| TS05 | IDS 전용/alert 설정으로 요청 통과 | SID·모드/action·요청/패킷 | 지원 IPS/drop·동일 요청·정상 회귀 |

TS03은 테스트 파일에서만 하고 시스템 문맥을 광범위하게 바꾸지 않는다. TS05 IPS 미지원이면 실패 근거를 남기고 비활성 SID → 탐지 복구 사례로 대체한다. IPS 성공으로 계산하지 않는다.

후속 사례는 다음 순서로 추가한다.

1. 차단 정책 이후 기존 state만 유지.
2. 잘못된 반환 경로로 요청만 도달.
3. enable 누락으로 재부팅 후 미기동.
4. TLS 인증서 이름/신뢰 체인 오류.
5. VPN은 연결됐으나 터널 내부 허용 누락.

잘못된 GW와 실제 비대칭 라우팅은 구분한다. 비대칭을 주장하려면 유효한 두 번째 경로와 방향별 패킷이 필요하다.

## 9. 최종 검수와 측정

| TC | 시험 | 기대 | 실제 |
|---|---|---|---|
| 01 | 외부 → WAN HTTPS·가상 구매 | 성공 | 미측정 |
| 02 | 외부 → SSH·DB·5000·관리 포트 | 비노출/차단·원인 확인 | 미측정 |
| 03 | ADMIN → 서버 SSH·HTTPS | 성공 | 미측정 |
| 04 | USER → 서버 HTTPS | 성공 | 미측정 |
| 05 | USER → SSH·ADMIN·관리 UI | 차단 | 미측정 |
| 06 | 앱/DB 주소·추가 리스너 | 루프백·비노출 확인 | 미측정 |
| 07 | enforcing + 업무 | 성공 | 미측정 |
| 08 | IDS 식별자 | SID 경고·통과 | 미측정 |
| 09 | 지원 IPS/drop 동일 요청 | 차단 또는 미지원 표시 | 미측정 |
| 10 | 서버 재부팅 후 | 업무·정책 유지 | 미측정 |
| 11 | 임시 listener·정비 NIC 제거 후 | 우회·불필요 노출 없음 | 미측정 |
| 12 | 실습 설정 백업 복구 후 | 같은 결과 | 미측정 |

TCP timeout·RST·TLS·HTTP 4xx/5xx와 차단 주체를 구분한다. 캠페인 유효 기간·계약 상태 때문에 발생하는 업무 거절을 네트워크 장애로 해석하지 않는다.

- **검수:** 수행·통과·실패·미수행 수를 모두 기록.
- **업무:** 고정 GET·로그인·구매·주문·이미지 등록의 전후 비교.
- **탐지/차단:** 지정 테스트 집합에서만 해석, 일반 공격 탐지율로 확대하지 않음.
- **복구:** 감지·원인 확인·수정·회귀 완료 시각. 단일 건을 평균 MTTR로 쓰지 않음.
- **성능:** 같은 경로·요청·낮은 동시성의 지연·실패·CPU/RAM 비교. 상용 장비 성능으로 해석하지 않음.

시각을 맞추고 2026-11-25T14:30:00+09:00처럼 시간대까지 기록한다. 결과는 실행 후 채운다.

## 10. 기록 템플릿과 공개 자료

### Phase 기록

~~~markdown
# Phase XX: 제목
- 일시·실제 시간·버전:
- 개념·원리·해결할 문제:
- 고객 인프라에서의 용도:
- 사전 상태·백업·콘솔:
- 명령·GUI·설정과 옵션 의미:
- 기대·실제 결과:
- 정상/실패 검증 증거:
- 장애·가설·분석·복구:
- 동일 요청·정상 업무 회귀:
- 면접 질문과 내 답변:
- 배운 점·한계·후속 작업:
~~~

### 장애 보고서

~~~markdown
# TSXX: 고객이 관찰한 증상
- 요구사항·검수 ID:
- 실제 장애 / 의도적 재현:
- 영향: 누가 어떤 업무를 못 했는가?
- 정상 기준선·주입한 변경 하나:
- 가설과 반증 방법:
- 증거 위치·시각·5-tuple·로그·SID/규칙 ID:
- 마지막 정상 / 첫 비정상 지점:
- 확인한 원인:
- 변경 전후·복구:
- 실패 요청·정상 업무·금지 통신 재검증:
- 감지·분석·조치·복구 검수 완료 시각:
- 재발 방지·롤백·한계:
~~~

원본 PCAP·DB 덤프·OPNsense 백업·키·환경 파일은 비공개로 둔다. 공개 폴더에는 마스킹한 발췌만 넣고 실제 내용을 확인한다. gitignore는 이미 공유한 파일의 내용을 제거해 주지 않는다.

증거에는 실험 ID·파일·위치·시간 범위·입증 사실·마스킹·원본 해시를 기록한다. 비밀번호·Authorization·Cookie·SECRET_KEY·구독 식별자·실제 개인정보를 공개하지 않는다.

## 11. 최종 포트폴리오

하나의 프로젝트를 네 관점으로 소개한다.

| 관점 | 실제 기술 | 연결 직무 |
|---|---|---|
| 물리 Linux | RHEL·NetworkManager·사용자·systemd·LVM 실습 | 서버/인프라 |
| 서비스 배포 | Nginx·MySQL·Waitress·HTTPS·자동 기동 | IT 운영 |
| 망·방화벽 | OPNsense·정책·DNAT·DMZ·state·패킷 | 네트워크 보안 |
| 탐지·장애 | Suricata·firewalld·SELinux·로그·5건 | 솔루션 기술지원 |

별도 VM의 LVM/RAID를 이온 물리 디스크 구성으로 표현하지 않는다. 각 실습의 위치를 명시한다.

~~~text
rhel-network-security-lab/
  README.md
  architecture/
    physical-topology.png
    logical-topology.png
    asset-inventory.md
    ip-plan.md
    versions.md
  learning/
    01-hardware.md
    ...
    15-portfolio.md
  policies/
    customer-requirements.md
    firewall-nat.md
    host-security.md
  troubleshooting/
    TS01-app-unit.md
    TS02-host-firewall.md
    TS03-selinux.md
    TS04-dnat.md
    TS05-ids-ips.md
  evidence-public/
    index.md
    screenshots/
    redacted-logs/
  operations/
    backup-restore.md
    daily-checks.md
    known-limitations.md
  acceptance-results.md
  final-report.md
  demo-script.md
~~~

이 구조는 앞으로 만들 산출물 계획이며 이번 요청에서 모두 생성한 것은 아니다.

**README:** 목표·역할·구성도·요구사항·대표 장애 3건·실제 검수·상세 문서 링크. 전체 명령을 첫 화면에 나열하지 않는다.

**최종 보고서:** 문제/요구사항 → 물리·논리 설계 → RHEL → 서비스 → 정책/NAT → IDS/IPS → 장애 → 검수/복구 → 한계. 본문 8~12쪽을 출발점으로 자세한 명령과 장애는 링크로 둔다.

### 5~7분 시연

1. 1분: 이온 RHEL·OPNsense 구성과 요구사항.
2. 1분: 서비스·리스너·SELinux·재부팅 유지.
3. 1~2분: 외부 HTTPS 성공·ADMIN SSH 성공·USER SSH 실패.
4. 1분: IDS와 실제 검증한 IPS/미지원 범위.
5. 1~2분: 대표 장애 전후 증거·원인·복구.

저장 캡처/녹화라면 표시하고 시연 때문에 보안 기능 전체를 끄지 않는다.

### 이력서 문장 예시

> 갤럭시북 이온에 RHEL 기반 업무 서버를 구축하고 OPNsense로 관리자·사용자·DMZ를 분리했다. MySQL 기반 CampaignHub를 Nginx/Waitress로 배포하고 firewalld·SELinux·정책·DNAT·Suricata를 검수했다. 패킷과 로그로 장애 [실제 완료 건수]건을 분석하고 복구·회귀 검증 기록을 작성했다.

실제로 수행한 항목만 남기고 공란은 실제 값으로 채운다. 개인 실습을 고객사 경력·침해사고 실적으로 바꾸지 않는다.

## 12. 핵심 완료 후 확장 순서

| 순서 | 확장 | 추가 시간 추정 | 증거 |
|---|---|---:|---|
| 1 | IKEv2 IPsec site-to-site | 4~6h | SA·암호화·내부 정책·장애 |
| 2 | 별도 하위망 정적 경로 | 2~3h | next-hop·반환·필터 |
| 3 | RAID1 장애·교체·재동기화 | 2~3h | 별도 VM 디스크·멤버·복구 |
| 4 | 실제 802.1Q VLAN | 3~5h | 태그·access/trunk·정책 |
| 5 | 장애 총 10건 | 3~5h | 재현·원인·회귀·예방 |
| 6 | remote-access·WAF·중앙 로그 | 별도 | 목표 직무에 맞춰 하나씩 |

추가 시간도 환경 준비를 가정한 추정치다. IPsec은 직무 연관성이 높으므로 핵심 직후 먼저 한다. 38시간 완료와 VPN 포함 완료를 구분한다.

**IPsec 설계 예:** 외부망에 OPNsense B 172.20.10.2, 원격망 192.168.60.0/24를 추가한다. A DMZ와 policy-based IKEv2 터널을 만들고 지정 원격 PC만 서버 SSH/HTTPS를 허용한다. IKE/Child SA와 내부 업무 허용을 따로 검수한다. site-to-site와 개인 단말 remote-access는 다르다.

**정적 경로:** 직접 연결된 ADMIN/USER/DMZ에는 별도 정적 경로가 필요하지 않다. USER 뒤 별도 라우터·하위망을 만들어 왕복·필터를 검증한다.

기본 과정 전에 Wazuh·SIEM·EDR·클러스터를 추가하지 않는다. 지원 제품이 정해지면 지금 검증한 정책·NAT·세션·운영 원리를 해당 용어와 연결한다.

## 13. 완료 체크리스트

- [ ] 모델·자원·NIC·설치 대상·백업 확인.
- [ ] RHEL·저장소·계정·재부팅 확인.
- [ ] Python 3.12 가상환경·기존 의존성 검증.
- [ ] MySQL 유지·실제 포트와 앱 설정 일치.
- [ ] 가상 데이터·실습 사본의 업무 동작.
- [ ] HTTPS·루프백·systemd·재부팅 검수.
- [ ] firewalld·enforcing 유지 상태의 정상 업무.
- [ ] OPNsense 실제 경유를 양측 캡처로 확인.
- [ ] ADMIN/USER/DMZ와 최소 허용 검수.
- [ ] 차단 주체·NAT·리스너·앱 오류 구분.
- [ ] IDS와 실제 지원/검증한 IPS 범위 기록.
- [ ] 필수 장애 5건 원인·복구·회귀 증거.
- [ ] 실습 설정 백업 한 가지 이상 실제 복구.
- [ ] 임시 listener·정비 NIC·우회·허용 정리.
- [ ] 미수행 RAID/VPN/VLAN과 완료 항목 구분.
- [ ] 공개 자료 비밀정보·개인정보 제거.
- [ ] README·보고서·운영·시연 연결.

**첫 행동:** 이온 모델·자원·백업·유선 NIC를 확인하고 RHEL 설치 매체를 준비한다. 첫 목표는 부팅과 NIC 인식이다. 이후 정상 업무 서비스를 올리고 OPNsense를 그 서비스의 실제 경로에 배치한다.

## 14. 참고와 확인 범위

사용자 커리큘럼·기존 로드맵·프로젝트 README·의존성·DB 설정·실행 코드·로컬 패키지 메타데이터를 바탕으로 수정했다. 이번 작업에서 OS 설치·서비스 실행·DB 변경·망 구성·코드 수정을 수행하지 않았다.

공식 문서의 관련 내용을 작성 시점에 확인했다. 실제 이온 호환성·전체 패키지 조합·가상 NIC IPS는 실습에서 검증해야 한다. 예시 명령은 실행 결과가 아니다.

- [개인 개발자 구독](https://developers.redhat.com/articles/faqs-no-cost-red-hat-enterprise-linux?source=sso): 계정·이용 조건.
- [RHEL Python](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/installing_and_using_dynamic_programming_languages/assembly_installing-and-using-python_installing-and-using-dynamic-programming-languages): Python 3.12·가상환경.
- [RHEL MySQL](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_using_database_servers/assembly_using-mysql_configuring-and-using-database-servers): 버전·서비스·권한.
- [RHEL Nginx](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/deploying_web_servers_and_reverse_proxies/index): 프록시·TLS.
- [RHEL firewalld](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/configuring_firewalls_and_packet_filters/index): zone·영구 설정.
- [RHEL SELinux](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/using_selinux/index): 문맥·AVC·복구.
- [RHEL LVM](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/configuring_and_managing_logical_volumes/index): 저장소 계층·확장.
- [OPNsense 규칙](https://docs.opnsense.org/manual/firewall.html): state·순서·자동 규칙.
- [OPNsense NAT](https://docs.opnsense.org/manual/how-tos/nat_reflection.html): 변환·필터.
- [OPNsense IDS/IPS](https://docs.opnsense.org/manual/ips.html): HOME_NET·모드·drop·NIC 조건.
