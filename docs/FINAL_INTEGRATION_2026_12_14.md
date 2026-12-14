# 최종 팀원 코드 통합 — 2026-12-14

> 이후 클라우드 배포·신규 키 반영·APK 1.1.0 빌드를 완료했습니다. 최신 결과는 [배포 기록](DEPLOYMENT_2026_12_14.md)을 확인하세요. 아래 초기 검증 시점의 미검증 항목과 구분하며, 노트북 실행 명령은 그대로입니다.

## 위치와 기준

- 워크트리: `D:\m14` (이 채팅에 연결)
- 브랜치: `codex/final-integration-2026-12-14`
- 시작 커밋: `ecc96a0c2581c4e7fb6c1441669870dd266e8eea` (현재 PC 최신 코드, 기존 배포 main의 앱 변경과 이후 APK 경로 복구 포함)
- 팀원 원본: `D:\maeum-2nd최종-main (2)`
- 이전 C 워크트리와 D:\m7 빌드 환경은 그대로 보존했습니다. 별도 GitHub 저장소와 합치는 작업은 취소된 상태입니다.
- 초기 통합 검증은 로컬 파일 병합·검증 범위였습니다. 이후 사용자의 정상 동작 확인과 GitHub 반영 요청에 따른 기록은 [PR #5](https://github.com/taehyunpark84-lang/maeum-2nd/pull/5)를 참조합니다. 클라우드 배포는 후속 단계입니다.

## 반영 내용

1. 온라인 및 mock 피드에 다람쥐 스티커 22종 선택 댓글. 서버도 허용된 ID만 받습니다. 이전 글 댓글은 그대로 조회·표시합니다.
2. 그림 버튼 안내를 계정+대화방별로 기억합니다. 8초 자동 닫힘을 제거하고 안내 말풍선을 직접 눌러 닫습니다. 그림 버튼을 눌러도 안내 자체는 닫지 않습니다.
3. 팀원의 별도 감정 평가 스크립트와 제공 평가 자료를 보관했습니다. 운영 채팅 경로에 새로 연결하거나 이번에 유료 실행하지 않았습니다.
4. 새 개발 인스턴스 `final`의 앱 ID·slug·scheme·저장 키를 분리했습니다. 기존 기본/개발/next/integration 설정은 유지합니다.

사용자 요청에 따라 이름 **마음이 머무는 곳**, 대화방 진입 시 로딩 말풍선 제거·높이/스크롤 확정 후 표시, APK 빌드의 D 캐시·짧은 스테이징·CMake 해시 경로/250자 제한을 유지했습니다. `OnlineChat.tsx`에는 안내 호출과 그림 버튼 핸들러만 병합했으며 `scripts/build-test-apk.ps1`은 시작 커밋과 동일합니다.

팀원 폴더에 들어 있던 이전 버전으로 되돌리면 사라지는 기존 보완도 보존했습니다: 감정 기록의 세션+메시지 식별자, SMTP 미설정 시 인증번호 비출력, 계정 전환/늦게 도착한 응답 보호, 공유 Python 환경 설치 차단, 활성화된 회귀 테스트. 이미 적용된 q126 마이그레이션을 예전 형식으로 교체하지 않았습니다. 감정 판단/GPT/그림 생성 핵심 코드·모델·lockfile은 팀원 원본과 기존 최신본이 같았습니다.

## 새 환경과 키

- SQLite: `D:\m14\backend\storage\maeum-final.db`, Alembic `r127_shared_post_poem`.
- 업무 테이블 **23개 모두 0건**, integrity_check=ok, foreign_key_check=0, Alembic schema check 성공. 기존 회원·대화·작품·DB는 복사하지 않았습니다.
- `backend/.env`는 사용자가 신규 OpenAI 키를 넣은 기존 C 통합 워크트리의 `backend/.env`를 출력 없이 연결해 작성했습니다. 새 환경의 DB/저장소/감정 URL만 분리했습니다. 팀원의 환경 파일·키는 사용하지 않았습니다.
- AI_MODE=openai. 나머지 모델별 설정은 갱신된 기존 로컬 환경 값을 유지했습니다. API health의 openai는 설정 확인이며 실제 OpenAI 인증 성공을 보장하지 않습니다.
- **추후 배포 필수 확인:** 사용자가 교체한 신규 로컬 키를 기준으로 유효성·모델 접근과 클라우드 비밀 설정의 갱신 여부를 확인해야 합니다. 이번에는 클라우드 키를 바꾸거나 유료 텍스트·그림 요청을 보내지 않았습니다. 기존 C `.env`를 나중에 다시 수정하면 새 워크트리 `.env`에 자동 동기화되지는 않습니다.
- `.env`, DB, 패키지, 모델 가중치, 로그, 번들은 Git 제외입니다.

## 실행 (PowerShell 네 창)

각 창에서 먼저 `cd D:\m14`를 실행하고 아래 명령 중 하나씩 실행합니다.

| 창 | 명령 |
|---|---|
| 1 감정 서버 | `.\scripts\run-local-development.ps1 emotion` |
| 2 API | `.\scripts\run-local-development.ps1 api` |
| 3 그림 작업자 | `.\scripts\run-local-development.ps1 worker` |
| 4 Expo | `.\scripts\run-local-development.ps1 mobile` |

포트는 API **8030**, 감정 **8031**, Expo **8084**입니다. 설정 파일은 Git 제외 `scripts/local-development.json`입니다.

PC: <http://127.0.0.1:8030/health>. 같은 Wi-Fi의 휴대폰: <http://172.30.1.15:8030/health>, Expo Go: `exp://172.30.1.15:8084`. 2026-12-14 확인한 현재 Wi-Fi IP는 **172.30.1.15**입니다. IP가 바뀌면 `mobile/.env`의 EXPO_PUBLIC_API_URL을 새 IP:8030으로 고치고 Expo를 다시 실행합니다. 새 DB이므로 새 개발용 계정을 가입합니다.

종료는 각 창의 **Ctrl+C**, 재실행은 같은 네 명령입니다. 키/서버 설정 변경 후 API와 worker, 모바일 설정 변경 후 Expo를 재실행합니다. 이미 포트를 사용 중인 다른 사용자 프로세스는 종료하지 않습니다. 이번 검증을 위해 시작한 API·감정·worker는 모두 종료했습니다.

## APK 빌드 설정 보존

새 환경의 캐시 `D:\m14b`, 스테이징 `D:\m14b\p`를 설정했습니다. 기존 `D:\m7` 캐시·스테이징과 공유하지 않습니다. 추후 APK 빌드 명령:

```powershell
cd D:\m14
. .\scripts\use-node.ps1
.\scripts\build-test-apk.ps1 -JavaHome "C:\Program Files\Java\jdk-21.0.12" -AndroidSdk "$env:LOCALAPPDATA\Android\Sdk"
```

출력은 `D:\m14\output\apk\maeum-2nd-test-arm64.apk`입니다. 이 스크립트의 시험용 APK 서명 정책은 기존과 같습니다. `.env`를 스테이징으로 복사하지 않는 동작도 보존했습니다. **이번 통합본의 APK 빌드는 아직 실행하지 않았습니다.** 새 스티커 정책은 서버와 모바일 모두 변경되므로 추후 실제 적용에는 API 배포와 APK 갱신이 필요합니다. 서버만 먼저 바꾸면 이전 APK의 글 댓글 등록은 422로 거부됩니다.

## 패키지·모델 관리

Python 3.14.7의 backend/emotion venv를 D에 각각 만들고 `maeum-shared.pth`로 검증된 `C:\dev\maeum-development`의 각 site-packages를 읽기 전용 참조합니다. 이 상태에서 pip 설치·업데이트·삭제를 하지 않습니다. 기존 setup-local.ps1 차단 장치도 적용됩니다.

Python 의존성을 바꾸려면 서버를 종료하고 해당 D:\m14 안의 `.venv`를 백업 이름으로 바꾼 뒤, 원래 `.venv` 경로에 독립 venv를 새로 만들고 해당 requirements.lock.txt를 설치합니다. 공유 .pth를 새 venv에 복사하지 않습니다. pip 캐시·TEMP/TMP도 D에 지정합니다. 기존 C 환경은 수정하지 않습니다.

mobile/node_modules는 기존 검증된 설치에서 **독립 복사**했으며 junction/hardlink로 공유하지 않습니다. `.cxx/.gradle/.expo` 캐시는 가져오지 않았고 lockfile은 바꾸지 않았습니다. 새 의존성 설치가 필요하면 D:\m14\mobile에서만 수행하고 npm 캐시를 D에 둡니다. 사용 Node는 24.21.0입니다.

감정 v2 safetensors는 원본과 SHA-256이 같아 기존 C 통합 워크트리의 모델 디렉터리를 읽기 전용으로 참조합니다. 451727976바이트 모델을 중복 복사하지 않았습니다. 원본 모델 디렉터리는 삭제·수정하지 않습니다. 준비 후 여유 공간은 C 약 1.90 GiB / D 약 198.52 GiB였습니다.

## 실제 검증 결과

- 모바일 타입 검사·린트 통과, 전체 **129개 통과**, skip 없음.
- 백엔드 전체 **215개 통과**, skip 없음. 스티커 22종 API/모바일 목록 일치, 기존 글 댓글 보존, 신규 회원의 가입 전 공개 피드 조회도 확인했습니다.
- 백엔드 검사는 PYTHON_DOTENV_DISABLED=1, OPENAI_API_KEY 빈 값, AI_MODE=mock, 접근 불가 EMOTION_URL, D의 별도 임시 DATA_DIR/DATABASE_URL에서 실행했습니다. 개발 DB에 테스트 계정·작품을 만들지 않았습니다.
- Android Expo export 성공, 새 스티커 정적 이미지 포함.
- API localhost/LAN health HTTP 200 / openai.
- 실제 감정 모델 추론: 합성 문장에 6감정 점수 반환.
- 새 worker 시작·동시 슬롯 8개 확인.
- 검증 후 새 개발 DB 23개 테이블이 계속 빈 상태이고 8030/8031 검증 포트가 해제된 것을 재확인했습니다.
- 검증 로그·합성 입력/출력·번들은 `D:\m14\tmp`에만 있습니다. 제공된 정적 평가 CSV/요약은 팀원 자료이며 이번 검증의 실행 기록과 다릅니다.

실제 휴대폰 화면 조작/설치, 새 APK 빌드, iOS, 신규 키로 유료 텍스트·PNG 생성은 미검증입니다. 로딩 말풍선·진입 흔들림 개선은 기존 검증 코드를 보존했고 새 휴대폰에서 재현 확인했다고 주장하지 않습니다.
