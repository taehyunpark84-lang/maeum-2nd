# 새 실제 AI 개발 환경 — 2026-12-01

> 2026-12-02 Wi-Fi 변경: 현재 API 주소는 http://172.30.1.17:8010, Expo Go 주소는 exp://172.30.1.17:8082입니다. mobile/.env에 반영했습니다. 아래 172.30.1.18은 최초 준비 당시 주소입니다.

> 후속 변경: 일반 채팅 감정 참고 및 작품 편집 구현으로 현재 이 개발 DB는 `m122_image_edit_instruction`입니다. 준비 당시 빈 상태였던 DB에 이후 사용 기록이 생겼으며 각 이전에서 기존 기록을 보존했습니다. 감정 기능은 [채팅 감정 참고 안내](CHAT_EMOTION_REFERENCE.md), 현재 작품 수정은 [원본 이미지 편집 안내](REQUEST8_IMAGE_EDIT.md)를 확인하세요. 아래 빈 DB 검증은 최초 환경 준비 시점의 기록입니다.

## 위치와 범위

- 경로: `C:\Users\smhrd1\.codex\worktrees\c719\maeum-latest`
- 브랜치: `codex/next-development`
- 시작 main: `970a79e1e5d936fd42d24d3af35f7f4513923db2`
- 기존 main/개발/검토 워크트리와 사용자 서버 8000/8001, SSH, 클라우드는 변경하지 않았습니다. 새 워크트리를 추가 생성하지 않았습니다.
- 환경 구성만 변경했습니다. 기존 그림 작업자 동시 8개 및 main의 기능·배경·카드 폭 수정은 시작 커밋 그대로입니다. 병합/푸시/배포하지 않습니다.
- 새 SQLite: 이 경로의 `backend/storage/maeum-next-development.db`. 기존 계정·대화·작품을 복사하지 않았습니다.

## PowerShell 창 4개에서 실행

각 창에서 먼저 다음 경로로 이동합니다.

```powershell
cd C:\Users\smhrd1\.codex\worktrees\c719\maeum-latest
```

| 창 | 실행 명령 | 역할/포트 |
|---|---|---|
| 1 | `.\scripts\run-local-development.ps1 emotion` | CPU 감정 모델, 127.0.0.1:8011, 준비 완료를 기다립니다 |
| 2 | `.\scripts\run-local-development.ps1 api` | API, 0.0.0.0:8010 |
| 3 | `.\scripts\run-local-development.ps1 worker` | 그림 작업자, 최대 동시 8개 |
| 4 | `.\scripts\run-local-development.ps1 mobile` | Expo LAN, 8082 |

PC: <http://127.0.0.1:8010/health>, 같은 Wi-Fi 휴대폰: <http://172.30.1.18:8010/health>. `status=ok`, `ai_mode=openai`를 확인합니다. Expo Go에서 `exp://172.30.1.18:8082` 또는 4번 창 QR을 엽니다. 표시 이름은 **마음이 머무는 곳 다음 개발**입니다. 새 개발 DB에서 새 계정을 만듭니다.

종료는 각 창에서 `Ctrl+C`입니다. 진행 중 그림 작업이 끝난 뒤 worker를 종료하세요. DB와 그림은 폴더에 남습니다. 재실행은 같은 네 명령입니다. 백엔드 `.env` 변경 후 API와 worker, 모바일 `.env` 변경 후 Expo를 재시작합니다. 포트가 사용 중이면 실행기가 중단합니다. 다른 Python/Node/SSH 프로세스를 일괄 종료하지 않습니다.

Wi-Fi IPv4는 준비 시 `172.30.1.18`로 확인했습니다. 변경되면 `mobile/.env`의 API URL만 `http://새IP:8010`으로 바꾸고 Expo를 재시작하세요. 방화벽과 휴대폰 연결은 실제 기기에서 별도로 확인합니다.

## 이 워크트리의 설정

Git 제외 `scripts/local-development.json`:

```json
{
  "ApiPort": 8010,
  "EmotionPort": 8011,
  "ExpoPort": 8082,
  "DatabaseName": "maeum-next-development.db",
  "ModelDirectory": "C:/dev/maeum-development/scripts/emotion_server/koelectra_emotion6_multi_best"
}
```

실행기의 기존 기본값 8000/8001/8081 및 `maeum-development.db`는 보존합니다. 명시적인 실행 매개변수가 JSON보다 우선합니다. DB 경로는 현재 워크트리 storage 내부로 검증합니다.

`backend/.env`는 기존 로컬 서버 환경에서 실제 키를 출력하지 않고 연결했습니다. `AI_MODE=openai`, `TEXT_MODEL=gpt-6.1-terra`, `IMAGE_MODEL=gpt-image-2.6-flare`, `EMOTION_URL=http://127.0.0.1:8011`과 이 워크트리의 절대 DATA_DIR/SQLite URL을 사용합니다. 키는 서버 파일에서만 읽으며 실제 호출에는 비용이 발생합니다.

`mobile/.env`는 다음 공개 설정만 포함합니다.

```dotenv
EXPO_PUBLIC_APP_MODE=api
EXPO_PUBLIC_LOCAL_DEVELOPMENT=1
EXPO_PUBLIC_DEVELOPMENT_INSTANCE=next
EXPO_PUBLIC_API_URL=http://172.30.1.18:8010
```

`next` 설정에서 앱 slug/scheme/iOS·Android ID와 토큰·로컬 기록·생각방 저장 키(`maeum2nd.development.next`)를 기존 개발·클라우드와 분리합니다. 플래그가 없으면 기존 기본 동작을 유지합니다. 기존 APK의 서버 주소는 바뀌지 않습니다. Expo Go 내 분리는 저장 namespace와 프로젝트 ID 수준이며 독립 APK 설치 검증은 하지 않았습니다.

## 설치와 저장 공간

- 시작 C 여유 약 4.48GB. Node 24.21.0/npm 11.19.0, Python 3.14.7 사용. 새 패키지 다운로드와 lockfile 변경 없음.
- 모바일 `node_modules` 약 0.59GB는 검증된 기존 설치에서 **독립 파일 복사**했습니다. junction/하드링크가 아니므로 여기서 npm 설치·삭제해도 기존 패키지는 바뀌지 않습니다. 의존성 변경은 이 mobile에서 Expo SDK 58 호환성을 확인하고 진행합니다.
- `backend/.venv`, `scripts/emotion_server/.venv`는 새로 만들었습니다. 각 `Lib/site-packages/maeum-shared.pth`로 기존 환경의 대응 site-packages를 읽기 참조합니다. 소스와 DB는 새 워크트리 것을 사용합니다. 실행기는 `PYTHONDONTWRITEBYTECODE=1`로 참조 패키지에 pyc를 쓰지 않습니다.
- 두 Python 환경은 **참조 상태에서 pip install/uninstall/upgrade를 실행하지 않습니다**. 특히 uninstall은 기존 패키지 파일을 지울 수 있습니다. 의존성을 바꾸기 전 실행 중인 이 워크트리 서버를 종료하고, 새 venv에 로컬 `requirements.lock.txt` 전체를 설치한 후 기존 venv 대신 전환하세요. 또는 `.pth` 파일을 제거하고 ensurepip 후 lockfile 전체를 설치해 독립화합니다. 감정 모델 쪽은 torch 등 대용량이므로 먼저 디스크 여유를 확인합니다. 원본 venv의 설치/삭제는 하지 않습니다.
- 모델 451,727,976바이트는 외부 `ModelDirectory`를 **읽기만** 참조합니다. 모델 코드는 local_files_only/trust_remote_code=False/use_safetensors=True를 사용합니다. 모델 다운로드·학습 pickle 실행·원본 변경 없음. 기존 환경 경로를 옮기면 참조를 갱신해야 합니다.
- 실제 키/.env/venv/node_modules/DB/모델/검증 결과는 Git 제외입니다. 검증용 합성 입력·PNG·로그·Android 번들은 `tmp/local-development`에만 있습니다.

## 검증 결과

- 새 DB: Alembic `j119_private_actions_panel`, schema check `No new upgrade operations detected` 통과.
- 백엔드: dotenv 읽기 비활성화, 빈 API 키, AI_MODE=mock, Git 제외 tmp SQLite에서 **112개 통과**. 실제 개발 DB와 실제 API 호출을 사용하지 않았습니다.
- 모바일: **타입 검사·린트 통과, 전체 65개 통과**. 기존/개발/next 앱 ID 및 저장 namespace 분리 검증을 기존 테스트에 포함했습니다.
- 실제 AI: 앱의 TEXT_PROFILES/IMAGE_OPTIONS와 합성 입력으로 텍스트 응답 1회 및 PNG 1회 생성·디코딩(1024×1536) 통과. 앱 DB에 검증 계정·대화·작품을 쓰지 않았습니다. `tmp/local-development/real-ai-verification.json` 참조.
- localhost 및 LAN API health `ok/openai`, 새 감정 서버 실제 KoELECTRA 추론 및 백엔드 어댑터 연결(6감정 점수 합 100) 통과. 분류 정확도 평가는 아닙니다.
- 새 worker 시작 로그에서 최대 동시 8개 확인. 실제 worker의 과금 그림 작업 접수는 하지 않았고 작업 처리 회귀는 mock 테스트로 확인했습니다.

- Android Expo 매니페스트의 다음 개발 앱 이름/slug 및 LAN 주소 확인. 실제 Android 번들 **1,677 모듈** 생성과 API 8010·next 저장 namespace 포함 확인. `tmp/local-development/environment-verification.json` 참조.
- 최종 업무 테이블 **19개 모두 0건**, integrity_check=ok, foreign_key_check 위반 없음. 이미지·썸네일·백업 파일 없음.
- backend/감정 venv pip check 통과. 기존과 모바일/백엔드/감정 lockfile SHA256 일치.

휴대폰 터치·로그인부터 작품 생성까지 전체 조작, APK 빌드·설치, iOS 검증은 미검증입니다. 클라우드 접속·배포도 하지 않았습니다.

설정 시 [Expo SDK 58](https://docs.expo.dev/versions/v58.0.0/), [환경변수](https://docs.expo.dev/guides/environment-variables/), [동적 앱 설정](https://docs.expo.dev/workflow/configuration/) 공식 문서를 확인했습니다.

- 최종 확인: 검증용 실행기 4개와 해당 자식만 종료, 기존 8000/8001 서버 PID 유지. 새 8010/8011/8082 포트 해제. 최종 재측정 C 여유 약 1.7GB(실행 중 시스템 사용량에 따라 변동). 이 워크트리의 node_modules 약 605MB, 검증 tmp 약 27MB. 실제 개발 DB는 종료 후에도 19개 업무 테이블 0건/무결성·외래 키 정상.
