> **현재 상태:** 팀원 ZIP 통합 및 검증 완료. 아래의 최초 준비 기록 중 m122/19개 테이블·기존 모델·미병합 설명은 준비 당시 기록입니다. 현재 설정과 결과는 [팀원 ZIP 통합 결과](TEAMMATE_INTEGRATION_2026_12_07.md)를 우선합니다. 실행 경로·네 창 명령·포트는 같습니다.

# 통합 검증 환경 — 2026-12-07

## 기준과 위치

- 경로: `C:\Users\smhrd1\.codex\worktrees\maeum-integration-20261207\maeum-latest`
- 브랜치: `codex/integration-2026-12-07`
- 원격 main 확인 후 기준 커밋: `829a35939c22c3d7a9e79d023da7eac4ecbc352f`.
- 팀원 변경사항은 아직 통합하지 않았습니다. 이후 팀원 브랜치/커밋을 지정해 이 환경에서 병합·회귀 확인합니다.
- 기존 main, 개발/검토 워크트리, 사용자 서버, 클라우드는 변경하지 않았습니다.

## 로컬 설정과 분리

Git 제외 `scripts/local-development.json`: API 8020 / 감정 8021 / Expo 8083, DB `maeum-integration.db`, 기존 감정 모델 경로 참조. 준비 시 세 포트가 비어 있음을 확인했습니다.

`backend/.env`에만 기존 로컬 서버 키를 출력 없이 연결했습니다. `AI_MODE=openai`, `TEXT_MODEL=gpt-6.1-terra`, `IMAGE_MODEL=gpt-image-2.6-flare`. 키와 환경 파일은 Git/앱에 포함하지 않습니다. API/worker 실행 후 실제 대화·그림 요청은 API 사용료가 발생합니다. 이번 준비에서는 유료 OpenAI 호출을 새로 하지 않았습니다. health의 openai 표시는 모드 확인이며 실제 모델 응답 검증과 구분합니다.

새 DB는 이 워크트리의 `backend/storage/maeum-integration.db`입니다. 기존 DB·계정·대화·작품을 복사하지 않았습니다. Alembic `m122_image_edit_instruction`, 업무 테이블 19개 모두 0건, integrity/foreign_key_check 및 `alembic check` 통과. 검증 후에도 비어 있습니다.

`mobile/.env`: api 모드, 로컬 개발 플래그 1, 개발 인스턴스 integration, API 주소 `http://172.30.1.18:8020`. 준비 시 Wi-Fi IPv4를 확인했습니다. 주소가 바뀌면 이 파일의 EXPO_PUBLIC_API_URL을 고치고 Expo를 재실행하세요.

통합 앱 이름은 **마음이 머무는 곳 통합 검증**, slug `maeum-integration`, scheme `maeumintegration`, 네이티브 ID `com.taehyun.park.maeum2nd.integration`, 저장 prefix `maeum2nd.development.integration`입니다. 기존 운영/dev/next 기본 동작은 유지합니다. 네이티브 식별자는 새 네이티브 빌드 시 적용되며 이번에 APK를 설치한 것은 아닙니다.

## 의존성 관리

Node 24.21.0, Python 3.14.7. 세 lockfile은 기준 환경과 일치하며 변경하지 않았습니다. C 드라이브 여유는 준비 전 약 8.75 GiB, 의존성 복사·검증 진행 중 약 5.65 GiB였습니다. 추가 설치는 하지 않았습니다.

- `mobile/node_modules`: c719 개발 환경에서 독립 파일 복사. junction/하드링크 공유가 아니므로 이후 설치가 기존 폴더에 전파되지 않습니다.
- 두 Python `.venv`: 이 워크트리에서 새로 생성하고 `maeum-shared.pth`로 `C:\dev\maeum-development`의 해당 backend/emotion `.venv\Lib\site-packages`를 참조합니다. 공유 패키지는 읽기 전용으로 취급합니다. **이 상태에서 pip install/uninstall/upgrade를 실행하지 마세요.** 의존성을 바꾸려면 실행 중인 이 환경의 서버를 종료하고, 이 워크트리의 해당 venv만 별도 이름으로 보존한 뒤 공유 .pth 없는 새 venv를 만들고 lockfile로 독립 설치합니다. 기존 환경이나 공유 패키지는 삭제·수정하지 않습니다.
- 감정 모델은 `C:\dev\maeum-development\scripts\emotion_server\koelectra_emotion6_multi_best`를 로컬 설정으로 참조합니다. 모델은 읽기만 하며 학습·덮어쓰기·패키지 설치에 사용하지 않습니다. 서버는 로컬 파일만 로드합니다.

## 실행 — PowerShell 네 창

각 창에서 아래 경로로 이동한 뒤 해당 서비스를 실행합니다.

```powershell
cd C:\Users\smhrd1\.codex\worktrees\maeum-integration-20261207\maeum-latest
```

| 창 | 명령 |
|---|---|
| 1 감정 서버 | `.\scripts\run-local-development.ps1 emotion` |
| 2 API | `.\scripts\run-local-development.ps1 api` |
| 3 그림 worker | `.\scripts\run-local-development.ps1 worker` |
| 4 Expo | `.\scripts\run-local-development.ps1 mobile` |

PC health: `http://127.0.0.1:8020/health`. 같은 Wi-Fi의 휴대폰에서는 `http://172.30.1.18:8020/health` 확인 후 Expo Go로 `exp://172.30.1.18:8083`을 엽니다. 새 DB이므로 새 검증 계정을 만드세요. 기존 클라우드/개발 계정은 이 DB에 없습니다.

종료는 각 창에서 Ctrl+C. 진행 중 그림 작업은 완료 후 종료하세요. 재실행은 위 네 명령을 다시 사용합니다. 키/백엔드 설정 변경 시 API와 worker, 모바일 환경 변경 시 Expo를 재실행합니다. 포트가 이미 사용 중이면 실행기를 중복 실행하거나 다른 사용자 서버를 종료하지 마세요.

## 완료한 검증

- 격리 mock 임시 DB 백엔드 전체 **242개 통과**.
- 모바일 타입 검사·린트·전체 **126개 통과**. 운영/dev/next/integration 앱 ID·저장 키 분리 및 기존 기본값 보존 확인 포함.
- Android Expo export 성공.
- 새 API localhost와 LAN health HTTP 200 / openai.
- 실제 감정 모델 추론: 합성 입력에 6감정 점수 반환.
- 새 worker 시작·동시 슬롯 8개 확인.
- 검증용 API/감정/worker만 종료했고 해당 포트의 수신 프로세스가 없음을 확인했습니다. 기존 사용자 프로세스는 중지하지 않았습니다.
- 검증 로그·번들·합성 입력/출력은 Git 제외 `tmp/integration/`에만 있습니다.

백엔드 검사는 PYTHON_DOTENV_DISABLED=1, OPENAI_API_KEY 빈 값, AI_MODE=mock, 별도 임시 DATA_DIR/DATABASE_URL에서 `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`를 실행했습니다. 모바일은 Node 경로를 적용하고 `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd test`, `node node_modules/expo/bin/cli export --platform android --output-dir ../tmp/integration/android-bundle`을 실행했습니다.

실제 휴대폰 조작, APK 빌드/설치, iOS, 이번 환경에서의 유료 텍스트·그림 생성은 미검증입니다. 팀원 코드 병합·GitHub 푸시·main 병합·배포는 하지 않았습니다.
