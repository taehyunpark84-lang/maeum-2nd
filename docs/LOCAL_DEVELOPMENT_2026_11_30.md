# 추가 수정용 로컬 개발 환경 — 2026-11-30

## 작업 위치

- 워크트리: `C:\dev\maeum-development`
- 브랜치: `codex/local-development`
- 시작 코드: GitHub 최신 main `96f566375ffbcaeb918fd01e887e5e7c0099a986`
- 이 채팅에 워크트리를 연결했습니다. 이후 수정·검증은 이 폴더에서 진행합니다.
- 개발 DB: `C:\dev\maeum-development\backend\storage\maeum-development.db` (SQLite)

기존 main 폴더와 검토 워크트리, 클라우드 앱·DB를 유지했습니다. 이 DB는 새로 만든 개발 전용 DB이며 클라우드 계정·대화·그림을 가져오지 않았습니다. 별도의 MySQL 설치나 DB 서버 실행은 필요하지 않습니다. 그림 파일도 이 워크트리의 `backend/storage`에 저장합니다.

## 실행 방법

Windows PowerShell 창 **4개**를 열어 각 창에서 아래 명령 한 묶음씩 실행하세요. 이미 같은 서비스를 실행한 창이 있으면 중복 실행하지 마세요.

**1. 감정 분류모델** — 준비 완료 메시지를 기다립니다.

```powershell
cd C:\dev\maeum-development
.\scripts\run-local-development.ps1 emotion
```

**2. API 서버** — 로그인·대화·개발 DB를 처리합니다.

```powershell
cd C:\dev\maeum-development
.\scripts\run-local-development.ps1 api
```

**3. 그림 작업자** — 그림 생성 요청을 처리합니다.

```powershell
cd C:\dev\maeum-development
.\scripts\run-local-development.ps1 worker
```

**4. Expo** — QR 코드로 휴대폰에서 앱을 엽니다.

```powershell
cd C:\dev\maeum-development
.\scripts\run-local-development.ps1 mobile
```

Node는 실행기가 이 노트북에 설치된 24.21.0 경로를 해당 터미널에만 적용합니다. 매번 venv 활성화나 패키지 재설치를 할 필요가 없습니다.

1. 노트북과 휴대폰을 같은 Wi-Fi에 연결합니다.
2. 노트북에서는 <http://127.0.0.1:8000/health>, 휴대폰 브라우저에서는 <http://172.30.1.18:8000/health>를 엽니다. `status: ok`, `ai_mode: openai`가 보여야 합니다.
3. Expo Go에서 QR 코드를 스캔합니다. 직접 입력 주소는 `exp://172.30.1.18:8081`입니다. 표시 이름은 **마음이 머무는 곳 개발**입니다.
4. 이전 로그인 정보가 남아 있으면 로그아웃하고 **개발용 계정을 새로 가입**합니다. 기존 클라우드 계정으로는 이 개발 DB에 로그인할 수 없습니다.
5. 공간 대화 → 요약 확인 → 그림일기 생성 → 갤러리 순서로 확인합니다. 그림 생성에는 worker가 필요합니다.

설치된 기존 APK는 클라우드 주소를 사용합니다. 이번 로컬 개발 화면은 Expo Go에서 해당 개발 프로젝트를 열어 확인합니다. 기존 검토 개발 앱과는 개발 저장 키를 공유할 수 있으므로 프로젝트를 바꿀 때 다시 로그인하세요.

## 종료와 재실행

종료할 때 각 PowerShell 창에서 `Ctrl+C`를 누릅니다. 그림 작업이 진행 중이면 완료 후 종료하는 편이 좋습니다. 이후 창을 닫아도 됩니다. DB·계정·그림은 폴더에 남습니다. 재실행할 때는 위의 네 명령을 다시 실행하고 Expo Go에서 프로젝트를 엽니다.

API 키나 백엔드 설정을 변경했다면 API와 worker를 모두 종료 후 재실행합니다. 모바일 `.env`를 변경했다면 Expo도 재실행합니다.

`8000` 또는 `8081` 포트 사용 중 오류가 나면 이전에 실행한 API/Expo 창에서 `Ctrl+C`로 종료하고 시작합니다. 다른 프로젝트의 Python/Node 전체를 종료하지 마세요.

## 실제 AI 및 감정모델

- `backend/.env`: `AI_MODE=openai`, 기존 로컬에서 검증했던 서버용 키를 새 워크트리의 이 파일에만 설정했습니다. 원본 환경 파일은 보존했습니다.
- 텍스트: `gpt-6.1-terra`, 이미지: `gpt-image-2.6-flare`. 실제 호출에 API 사용료가 발생합니다.
- `mobile/.env`: `EXPO_PUBLIC_APP_MODE=api`, `EXPO_PUBLIC_LOCAL_DEVELOPMENT=1`, API 주소 `http://172.30.1.18:8000`.
- 감정모델: KoELECTRA 6감정 분류, 로컬 CPU 실행. 모델은 기존 제공 safetensors를 복사하고 SHA256을 확인했습니다. 재학습 없이 실행합니다. 학습용 pickle은 복사하거나 실행하지 않았습니다.
- 모델 API는 `127.0.0.1:8001`에서만 열립니다. 앱 API가 이를 호출합니다. 모델 결과는 승인한 이야기의 그림 연출에 기존 조건에 따라 참고하며, 치료·진단 결과가 아닙니다.
- 기존 설계상 상담 화면은 준비 중 안내 화면입니다. 실제 상담 연결 기능은 이번 환경 구성에 포함하지 않습니다.

API 키·`.env`·가상환경·node_modules·모델 가중치·DB·생성 그림·검증 로그는 Git 제외입니다. 실제 키를 앱이나 Git에 넣지 않습니다.

Wi-Fi가 바뀌어 노트북 IP가 변경되면 `ipconfig`로 Wi-Fi의 IPv4를 확인한 다음, `mobile/.env`의 `EXPO_PUBLIC_API_URL`만 `http://새IP:8000`으로 수정하고 Expo를 재시작하세요. 방화벽 허용 창이 나오면 현재 사용 중인 네트워크에서 Node/Python 접속을 허용합니다.

## 설치와 검증 기록

- 백엔드와 감정모델은 각각 새로운 Python 3.14.7 venv를 만들었습니다. 기존 lockfile의 버전을 유지했습니다.
- 모바일 npm ci 완료. 타입 검사·린트·테스트 58개 통과.
- 백엔드 격리 테스트 81개 통과. 실제 개발 DB·키를 읽지 않는 별도 임시 DB/mock에서 회귀 검사했습니다.
- 개발 DB Alembic head `i118_community_feed`, schema check 통과. 업무 테이블 19개가 모두 비어 있으며 무결성·외래 키 검사 통과.
- 새 환경의 실제 텍스트 응답 1회, 실제 이미지 생성 1회 및 PNG 1024×1536 디코딩 확인. 합성 입력만 사용했고 앱 DB에 검증 기록을 넣지 않았습니다. 결과는 Git 제외 `tmp/local-development/real-ai-verification.json`.
- 감정모델 pip check 및 torch/transformers/safetensors 실제 import 통과. 실행기를 통한 API의 localhost/LAN health openai, 별도 worker 실행, 실제 KoELECTRA HTTP 추론과 백엔드 어댑터 연결 통과. 합성 문장에서 6개 감정 점수 합계 100 확인. 분류 정확도 평가는 아닙니다.
- Expo Go Android 매니페스트의 개발 앱 이름·LAN 번들 주소, 실제 Android 번들 1,668 모듈 및 로컬 API 주소 포함 확인. 결과는 Git 제외 tmp/local-development/environment-verification.json. 검증용 프로세스만 모두 종료했으며 사용자가 직접 위 명령으로 실행하면 됩니다.
- 휴대폰의 실제 터치 조작과 로그인부터 그림일기까지의 전체 확인, 독립 APK 빌드·iOS 검증은 별도입니다. 기존 lockfile의 Expo 권장 패치 차이는 이번에 자동 업데이트하지 않았습니다.
