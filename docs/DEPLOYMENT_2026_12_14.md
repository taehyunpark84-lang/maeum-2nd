# Google Cloud 배포 및 APK 1.1.0 — 2026-12-14

- 배포 코드: main `3f3f74f1e3b11ae63377573b10df96658d139204` ([PR #6](https://github.com/taehyunpark84-lang/maeum-2nd/pull/6)).
- 완료: 2026-12-14 14:38:21 KST.
- 대상: maeum-515107 / maeum-server / asia-northeast3-c.
- API: <https://34.158.202.133>, 릴리스 `/home/taehyun_park84/maeum-releases/main-3f3f74f`.
- 운영 backend: `/home/taehyun_park84/maeum-2nd/backend`.

## 신규 키와 서버 적용

사용자가 갱신한 기존 C 통합 워크트리 backend/.env의 OpenAI 키를 사용했습니다. 노트북 새 워크트리의 키와 같고, 이전 운영 키와 다름을 확인했습니다. SSH 표준입력과 권한 제한 임시 파일로만 전달했고, 운영 설정 적용 후 임시 키 파일은 제거했습니다. 키·환경 파일·토큰·DB는 Git/앱/공개 출력에 포함하지 않았습니다.

운영과 분리된 서버 위치에서 역할 모델 접근, 실제 텍스트 1회와 PNG 1회(1024×1024) 생성이 성공했습니다(API 비용 발생). 운영 .env에는 OPENAI_API_KEY와 MIN_APP_VERSION=1.1.0만 변경했으며 DB/저장소/SMTP/모델 등 다른 설정은 항목별 비교로 보존했습니다. 배포 후 운영 키와 갱신된 원본 키의 일치도 비공개 비교로 확인했습니다.

API·worker만 짧게 중지해 일관된 백업을 만든 뒤 검증한 소스로 교체하고 다시 시작했습니다. 감정/MySQL/Nginx 설정과 모델·기존 런타임 패키지는 변경하지 않았습니다. 동일 lockfile의 검증된 venv를 읽기 참조했으며 공유 런타임에 설치·삭제하지 않았습니다.

## 기존 데이터 보존

- 백업: `/home/taehyun_park84/maeum-backups/before-main-3f3f74f-20261214T053810Z` (권한 제한).
- MySQL 덤프, 기존 backend/.env/storage, 기존 코드·migrations·런타임 링크, systemd/Nginx/인증서 설정을 보존하고 아카이브·체크섬 검사.
- 기존 업무 테이블 **23개**의 모든 기존 열·행 수·행 해시 일치, 저장 파일 **36개**의 SHA-256 일치.
- Alembic **r127_shared_post_poem** 유지. upgrade/check, CHECK TABLE, 전체 외래 키 고아 레코드 검사 통과. 이번 변경에 새 스키마 마이그레이션은 없음.
- 계정·대화·작품·피드를 초기화하거나 노트북 DB를 업로드하지 않았습니다. 실제 사용자 계정으로 검증 요청을 보내지 않았습니다.
- 백업은 동일 VM 디스크에 있으며 외부 복제·전체 복원 리허설은 이번에 수행하지 않았습니다. 복구 시 배포 이후 데이터를 먼저 보존하고 코드/환경 복구를 검토합니다. DB/storage 전체 덮어쓰기·downgrade를 자동 실행하지 않습니다. 백업 env-original에는 교체 전 키가 있으므로 수동 복구 시 새 유효 키를 잃지 않도록 확인해야 합니다.

## 구형 APK 차단

클라우드는 버전 헤더가 없거나 1.1.0 미만·잘못된 형식의 API 요청을 **HTTP 426 / app_update_required** 및 최신 APK 설치 안내로 거절합니다. `/health`는 모니터링을 위해 열려 있습니다.

외부 HTTPS에서 버전 없음/1.0.0 요청 426, 1.1.0 미인증 요청 401, 1.1.0 로그인 입력 누락 422를 확인했습니다. 새 버전에도 인증 검사가 적용되며, 실제 사용자 비밀번호로 로그인했다고 주장하지 않습니다. 버전 검사는 호환성 정책이며 위변조 방지 앱 증명이나 인증을 대신하지 않습니다. 이미 캐시된 구형 앱 화면을 원격 삭제하지는 않습니다.

## 새 APK

- 파일: `D:\m14\output\apk\maeum-1.1.0-arm64.apk`.
- 기존 이름의 동일 파일: `D:\m14\output\apk\maeum-2nd-test-arm64.apk`.
- 크기: 103463665바이트, SHA-256: `638902cda919b8928a89ea7a50b620fc2174cf018cb6e1c331d4bccc6be8f5a7`.
- 표시 이름 **마음이 머무는 곳**, 앱 1.1.0 / Android versionCode 2 / com.taehyun.park.maeum2nd / arm64-v8a.
- BUILD SUCCESSFUL in 15m 38s, 641개 작업. D:/m14b 캐시·짧은 스테이징·CMake 경로 설정 유지.
- apksigner v2 검증 통과, 이전 배포 APK와 서명 인증서 동일. 실제 기기에서 업데이트 설치를 실행한 것은 아닙니다.
- APK의 실제 JS에서 클라우드 HTTPS 주소·버전 헤더·1.1.0 확인. Android 리소스 테이블에 스티커 22종 포함. 노트북 LAN API 주소와 신규 API 키 미포함 확인.
- 기존 시험용 서명 정책을 유지했습니다. APK는 Git 제외 output에만 있고 GitHub 릴리스 첨부나 다른 사람에게 전송하지 않았습니다.

재빌드:

```powershell
cd D:\m14
.\scripts\build-cloud-apk.ps1
```

## 노트북 개발 환경

mobile/.env는 로컬 api 모드·개발 final 인스턴스·172.30.1.15:8030을 그대로 유지합니다. backend/.env도 D:/m14/backend/storage/maeum-final.db와 로컬 감정 URL을 유지하고 MIN_APP_VERSION은 비활성 기본값입니다. 사용자 로컬 계정·대화·DB를 초기화하지 않았고 로컬 서버·Expo·기존 SSH 창을 중지하지 않았습니다.

[기존 PowerShell 네 창 실행](FINAL_INTEGRATION_2026_12_14.md)을 그대로 사용합니다. 클라우드 APK 실행기는 해당 프로세스의 공개 환경변수만 일시 적용하고 복원하므로 로컬 .env를 바꾸지 않습니다. 이번 D:/m14b 전용 Gradle 데몬만 정리했습니다.

## 최종 검증

- 노트북/클라우드 Linux: 별도 mock 임시 DB·빈 키·dotenv 차단으로 백엔드 **230개** 통과. 모바일 **131개**, 타입·린트 통과.
- 새 임시 MySQL 스키마에서 j119→r127·합성 기존 행 보존·최소 버전 제한·스티커22종·그림 수정 worker 확인 후 이번 임시 스키마만 제거.
- 실제 감정 모델 6점수, API localhost 및 외부 HTTPS health ok/openai. TLS 검증 유지.
- API/worker/감정/MySQL/Nginx active, API/worker NRestarts=0. 배포 완료 이후 검사 시점의 ERROR/CRITICAL/Traceback 0개, nginx -t 성공.
- 검증용 합성 데이터·PNG·로그는 운영 DB와 분리된 비공개 릴리스/노트북 Git 제외 tmp에만 있습니다.

미검증: 실제 휴대폰 설치·실제 사용자 로그인·iOS·실제 SMTP 발송·시연회 부하. 시연회용 Expo 클라우드/터널 전환은 적용하지 않았으며, 노트북은 별도 로컬 서버 방식으로 유지합니다.
