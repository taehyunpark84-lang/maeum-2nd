# 팀원 ZIP 통합 결과 — 2026-12-07

사용자의 **"zip파일대로 진행해주세요"** 지시에 따라 C:\최종프로젝트앱.zip의 기능·정책을 main 829a359 기준 통합 환경에 반영했습니다.

## 작업 위치와 범위

- 경로: `C:\Users\smhrd1\.codex\worktrees\maeum-integration-20261207\maeum-latest`
- 브랜치: `codex/integration-2026-12-07`, 시작 main `829a35939c22c3d7a9e79d023da7eac4ecbc352f` 및 환경 보존 커밋 `91c0291` 위에서 진행했습니다.
- ZIP의 환경 파일·실제 키/토큰·DB/개인 기록·설치된 패키지·Git 메타데이터는 가져오지 않았습니다. 현재 워크트리의 기존 비공개 서버 키와 독립 DB 경로를 유지했습니다.
- 다른 워크트리·main·기존 사용자 서버·클라우드는 변경하지 않았습니다. main 병합/푸시/배포는 하지 않았습니다.

## 적용한 변경

- 감정 분석은 앱 토글과 무관하게 기본 켜짐, 전체/문장별 70% 기준. GPT 독립 판단, 복합 감정·2위 감정 규칙, 불일치/판단 보류 시 확인 질문, 다음 사용자 답변 해석·확정 기록. 질문은 기본 3턴 간격 제한입니다. 이전 '점수 기준 없이 항상 감정 참고 전달' 정책은 새 채팅 경로에 적용하지 않습니다.
- ZIP의 v2 safetensors 모델 사용. 감정 태그는 ZIP처럼 SHOW_EMOTION_TAG=false로 숨김이며, 예전 답변 상단 디버깅 표시도 새 서버의 기본 경로에서는 제공되지 않습니다.
- 이번 방문(세션)의 새 대화로 그림 생성, 짧은 대화 안내와 나가기 전 제안, 확정 감정의 그림 반영.
- 이메일 가입·아이디 중복 확인/찾기·비밀번호 재설정/변경·내 정보·필수/선택 동의·재동의 화면.
- 감정 달력/육각형 리포트, 대화 삭제 후 감정 기록 유지 및 별도 삭제, 선택 동의 시 상담 권유. 실제 상담사 자동 연결·정보 전달은 추가하지 않았습니다.
- 시 선택 공유·편집/접기, 공통 하단 탭·로그아웃·날짜/시간·캐릭터 지침 변경, Windows 실행 도구와 선택적 터널 스크립트.

## 현재 환경

| 항목 | 설정 |
|---|---|
| API / 감정 / Expo | 8020 / 8021 / 8083 |
| LAN | 172.30.1.18 (Wi-Fi 변경 시 mobile/.env의 API 주소 변경 후 Expo 재실행) |
| DB | 이 워크트리의 backend/storage/maeum-integration.db |
| 마이그레이션 | r127_shared_post_poem (n123~r127 적용) |
| DB 상태 | 업무 테이블 23개 모두 0건, integrity/foreign_key_check 및 Alembic schema check 정상 |
| 감정 모델 | 이 워크트리의 scripts/emotion_server/koelectra_emotion6_v2_best |
| 채팅 | gpt-6.1-terra |
| 감정 판단·요약 | gpt-6-luna |
| 감정회의·그림 기획/시/설명 | gpt-6.1-sol |
| 이미지 | gpt-image-2.6-sunburst |

실제 키는 backend/.env에만 있습니다. 역할별 모델도 해당 파일에서 설정했으며 예전 TEXT_MODEL만 바꿔서는 새 역할별 모델이 변경되지 않습니다. 환경 설정 변경 후 API/worker를 재시작하세요.

Node 24.21.0 / Python 3.14.7 유지. Expo 58 공식 SVG 문서의 권장 15.16.0을 확인하고 `expo install react-native-svg -- --ignore-scripts --no-audit --no-fund`로 독립 node_modules에만 설치했습니다. 모바일 lockfile 변경은 ZIP의 SVG 및 관련 의존성 추가와 같습니다. Python lockfile은 변경하지 않았습니다. v2 가중치 약 431 MiB는 ZIP에서 이 워크트리에만 추출했고 Git에서 제외했습니다. 기존 모델은 수정하지 않았습니다.

Python venv의 공유 패키지 .pth 참조 방식은 유지하며 공유 폴더에는 설치/삭제하지 않습니다. 의존성을 바꾸려면 [환경 관리 절차](INTEGRATION_ENVIRONMENT_2026_12_07.md)에 따라 공유 .pth 없는 새 venv로 분리하세요. setup-local.ps1도 공유 .pth가 있으면 설치 전에 중단하도록 보완했습니다.

## ZIP 대비 보완한 통합 문제

- 신규 안내·상담 알림 저장 키에도 기존 integration STORAGE_PREFIX를 적용해 다른 앱 인스턴스와 분리했습니다.
- React 검사에 맞춰 애니메이션 값과 화면 상태 갱신을 수정했습니다. 계정 전환/로그아웃 시 리포트·이전 상담 알림이 섞이지 않도록 정리하고, 월별 리포트의 이전 요청이 최신 응답을 덮어쓰지 않게 했습니다.
- 대화 삭제 후 SQLite 메시지 번호가 재사용돼도 보관된 감정 기록을 덮어쓰지 않도록 감정 로그의 출처 키를 세션+메시지로 구분했습니다. 마이그레이션의 최초 기록 이관도 같은 형식입니다.
- SMTP 미설정 시 이메일·인증번호를 서버 로그에 출력하던 동작을 제거했습니다. 미설정 상태의 복구 메일 요청은 전송 실패로 안내합니다. 메일 수신·전송은 실제 SMTP 설정 전 사용할 수 없습니다. ZIP의 메일 계정·키는 복사하지 않았습니다.
- 테스트 간 rate limit 카운터를 격리하고, 그림 기획 인자/방문별 범위/미리보기 함수 변경에 맞춰 기존 회귀 검사를 수정했습니다. 기존 감정 테스트 전체 skip을 새 스트리밍·재시도·동의·모델 실패/불일치/사용자 확인 검사로 대체했습니다. 서비스의 실제 요청 제한은 유지합니다.

## 검증 결과

- 키·개발 DB·SMTP를 차단한 격리 mock DB: 백엔드 **214개 통과**, 건너뜀 없음. 이전 242개와는 교체된 감정 정책/매개변수 검사 구성 때문에 개수가 다릅니다.
- 모바일 타입·린트, 전체 **127개 통과**, Android Expo export 성공(SVG 포함).
- 새 API localhost/LAN health openai, v2 실제 합성 입력 추론 6감정 점수 반환, worker 동시 슬롯 8개 확인.
- 실제 API 과금 호출: gpt-6-luna 독립 감정 판단, gpt-6.1-terra 스트리밍 채팅, gpt-6.1-sol 그림 기획·시, gpt-image-2.6-sunburst PNG 생성(1024×1536) 성공. 총 4회 호출. 감정회의 전체 대화·요약 전체 흐름을 각각 유료 호출한 검증과는 구분합니다.
- 합성 입력·임시 검증 DB·PNG·번들·로그는 Git 제외 tmp/teammate-review 및 tmp/integration에만 있습니다. 개발 DB에는 검증 계정을 만들지 않았습니다.
- 검증을 위해 시작한 API/worker/감정 서버만 종료했습니다. 기존 사용자 서버·SSH/클라우드 서비스는 중지하거나 재시작하지 않았습니다.

실제 휴대폰 조작·APK 빌드/설치·iOS·실제 SMTP 메일 전송·터널 접속은 미검증입니다. 동의 문구는 ZIP의 초안 그대로이며, 실제 서비스 문구 확정이나 상담 연결 완료를 뜻하지 않습니다.

## 직접 실행·종료·재실행

PowerShell 네 창에서 각각 아래 경로로 이동합니다.

```powershell
cd C:\Users\smhrd1\.codex\worktrees\maeum-integration-20261207\maeum-latest
```

각 창에서 하나씩 실행하세요.

```powershell
.\scripts\run-local-development.ps1 emotion
.\scripts\run-local-development.ps1 api
.\scripts\run-local-development.ps1 worker
.\scripts\run-local-development.ps1 mobile
```

위 네 명령은 서로 다른 창에서 실행합니다. start-all.cmd로 네 창을 한 번에 열 수도 있습니다. 이 PC는 의존성 준비가 완료됐으므로 setup-local.cmd를 다시 실행할 필요가 없습니다. start-tunnel.cmd는 외부 터널용 별도 선택 기능이며 이번 검증에서는 실행하지 않았습니다.

PC: http://127.0.0.1:8020/health. 같은 Wi-Fi의 Expo Go: exp://172.30.1.18:8083. 새 이메일·필수 동의로 검증 계정을 생성하세요. 실제 대화/그림 요청에는 API 사용료가 발생합니다.

종료는 각 창에서 Ctrl+C. 그림 작업 완료 후 종료하고, 재실행은 같은 네 명령을 사용합니다. 모바일 환경 변경 시 Expo도 재시작합니다. 포트가 사용 중이면 다른 사용자 프로세스를 종료하지 말고 이 환경의 중복 실행 여부부터 확인하세요.
