# Google Cloud 배포 — 2026-12-07

- 배포 main: `c3247645a1eaa68564cb9bff3d8114e88cdb4409` (PR #4).
- 대상: maeum-515107 / maeum-server / asia-northeast3-c.
- API: https://34.158.202.133, 완료 2026-12-07 15:46:41 KST.
- 릴리스: `/home/taehyun_park84/maeum-releases/main-c324764`.
- 운영 backend: `/home/taehyun_park84/maeum-2nd/backend`.

## 보존·백업

그림 작업 0건 확인 후 API 접수를 중지하고 다시 작업을 확인한 뒤 worker를 중지했습니다. 아래 권한 제한 디렉터리에 MySQL 덤프, 기존 backend/.env/storage, 서비스/drop-in·Nginx·인증서 설정을 백업하고 아카이브와 해시를 검사했습니다.

`/home/taehyun_park84/maeum-backups/before-main-c324764-20261207T064618Z`

기존 업무 테이블 19개의 기존 모든 열/행 수/행 해시와 저장 파일 36개가 일치했습니다. 운영 키·DB 연결·저장 경로 및 모델 설정 외 환경 항목을 유지했습니다. 노트북 DB/개인 기록/.env를 업로드하지 않았습니다. 백업은 같은 VM 디스크에 있으며 외부 복제/전체 복원 리허설은 이번에 하지 않았습니다.

## 적용

- 커밋 고정 소스의 backend 114개 파일을 Windows/Linux 줄바꿈 정규화 후 검증. 운영 app/migrations 원본 파일 해시 일치 확인.
- Python lockfile이 운영과 같아 검증된 main-1056a1c/venv를 새 릴리스의 venv 링크로 읽기 참조했습니다. 공유 런타임에 패키지 설치/삭제를 하지 않았습니다. 의존성이 바뀌면 독립 venv로 분리해야 합니다.
- m122 → n123 → o124 → p125 → q126 → r127. Alembic upgrade/check, 기존 테이블 CHECK TABLE, 전체 외래 키 고아 레코드 검사 통과.
- 기존 감정 서버 코드·venv는 유지하고 새 drop-in `90-deploy-v2-20261207.conf`의 MODEL_DIR만 새 릴리스 v2 모델 경로로 설정한 뒤 재시작했습니다. 가중치 크기 451727976바이트, SHA-256 `e48a7f792d72797566b84d7cdb13d2c38e478996074ba8ac34962e55c3294132` 로컬/서버 일치. 모델 가중치는 Git 제외이며 서버에 별도 전송했습니다.
- 역할별 모델: 채팅 gpt-6.1-terra / 회의·그림 기획 gpt-6.1-sol / 감정 판단·요약 gpt-6-luna / 이미지 gpt-image-2.6-sunburst. EMOTION_CHAT=1. 운영 .env는 백업 후 승인된 모델 항목만 변경했습니다.
- API/worker/감정/MySQL/Nginx active. API/worker NRestarts=0. worker의 동시 처리 상수 8 유지.

## 검증

- 클라우드 Linux: 운영 키·DB 차단, 격리 mock 백엔드 214개 통과.
- 직접 생성한 임시 MySQL 스키마: j119 → 최신 r127 이전·기존 합성 레코드 보존·스키마 검사·설정 저장·그림 수정 worker 완료 확인. 검증용 스키마만 제거했습니다(기존 스크립트 성공 문구의 m122는 옛 표기이며 실제 head/결과 파일은 r127).
- v2 실제 6감정 추론 성공.
- 내부/외부 HTTPS health ok/openai, TLS 검증 유지. 외부 OpenAPI에서 감정 리포트·비밀번호 복구 경로 확인. 주요 보호 경로 비로그인 401.
- 운영과 분리한 릴리스의 합성 SQLite에서 실제 gpt-6-luna 독립 감정 판단과 gpt-6.1-terra 스트리밍 응답 각 1회 성공(API 비용 발생). 사용자 대화/계정은 사용하지 않았습니다. 이번 배포에서 실제 PNG 생성은 반복하지 않았으며 로컬 통합 검증의 PNG 성공과 구분합니다.
- Nginx 설정 정상. 배포 시작 이후 검사 시점까지 API/worker/감정 로그 ERROR/CRITICAL/Traceback 0개.
- 릴리스에 source.json, tests.log, mysql-rehearsal-ok.json, migration.log, result.json, live-verification을 보관합니다. 비공개 백업과 키는 Git에 포함하지 않습니다. Windows에서 복사한 임시 SSH 키는 검증 후 삭제했고 기존 원본 키의 권한/내용은 변경하지 않았습니다.

## 범위와 복구

서버 API·worker·v2 감정 서버·DB 스키마 배포입니다. 모바일 OTA/Expo 업데이트·APK/iOS 빌드·설치와 실기기/실제 SMTP 전송·부하는 미검증입니다. 기존 노트북 Expo LAN 환경과 사용자 서버·열린 SSH 창은 변경하지 않았습니다. 최신 모바일 기능은 최신 앱을 클라우드 API에 연결해 실행해야 합니다. SMTP는 별도 비공개 설정이 있어야 실제 발송됩니다.

복구 시 먼저 배포 이후 기록을 추가 백업하고 API/worker를 중지합니다. 백업의 old-app/old-migrations와 env-original, 보존된 이전 venv 링크를 복구하며 이번 v2 drop-in만 제거하고 감정 서버를 재시작할 수 있습니다. 추가 테이블/열을 둔 이전 코드 복구를 우선하고, DB 전체 덮어쓰기/downgrade는 자동 실행하지 마세요. 배포 후 사용자 기록/storage를 과거 백업으로 덮어쓰지 않습니다.
