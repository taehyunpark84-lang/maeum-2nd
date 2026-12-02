# 변경필요사항8 — 원본 이미지 편집

적용일: 2026-12-02
위치: `C:\Users\smhrd1\.codex\worktrees\c719\maeum-latest`
브랜치: `codex/next-development`

## 수정 내용

- 이전 작품 수정은 텍스트로 새 장면을 생성해 인물·성별·화풍 등이 달라질 수 있었습니다. 이제 선택한 작품의 원본 PNG와 변경 요청을 `images.edit`에 함께 전달합니다. 일반 그림 생성은 기존 `images.generate` 흐름을 사용합니다.
- 수정 작업에서는 GPT로 새 인물·화풍·구도를 다시 기획하지 않습니다. 요청한 부분만 바꾸고 인물의 정체성·성별·얼굴·의상·표정·자세·소재·배경·구도·색·빛·질감 중 요청하지 않은 요소를 유지하도록 지시합니다. 거울의 반사도 같은 인물의 변경으로 처리합니다.
- 수정 창은 원본 미리보기와 빈 **그림에서 변경할 부분** 입력란을 표시합니다. 예: “같은 인물과 배경을 유지하고 머리카락만 더 짧게 해줘”. 승인 이야기 전체를 다시 작성하는 방식이 아닙니다.
- 제목과 시, 원래 승인 이야기 및 대화 출처 범위를 유지합니다. 작품 설명만 편집 결과 이미지를 보고 다시 작성합니다. 수정 요청은 별도 `revision_instruction`에 저장해 다음 일반 작품의 이야기로 대체되지 않게 했습니다.
- 연속 수정은 현재 선택한 최신 작품 이미지를 기준으로 합니다. 원본이 없으면 새 장면 생성으로 대체하지 않고 실패를 안내합니다. 편집 결과가 비었거나 유효한 PNG가 아닌 경우도 실패 처리합니다.
- 기존의 성공 후 원본 교체/게시물 삭제/새 작품 비공개 보관, 실패 시 원본 보존, 작업자 동시 8개, 재시도·소유권·중복 방지 흐름은 유지합니다. 시연 모드는 실제 편집을 수행하지 않고 원본을 사용합니다.
- 이전 방식의 대기/실패 작업도 원본 편집 흐름으로 전환합니다. 기존 텍스트 생성 임시 파일은 재사용하지 않으며, 새 편집 결과는 버전별 파일명으로 재시도 시 재사용합니다. 이미 완료된 과거 작품은 자동 복구하거나 변경하지 않습니다.
- 대화/작품 삭제 시 별도 수정 요청도 함께 지웁니다. 이미지와 수정 요청은 공개 피드 입력에 추가하지 않습니다.

## 검증

- 실제 키와 개발 DB를 차단한 별도 mock 임시 DB에서 백엔드 전체 **240개 통과**. 수정 API, 수정 원문/승인 이야기 분리, 실제 원본 바이트의 SDK 전달, 머리/밝기/흑백/크기 지침, 불량 결과, 원본 부재, 저장 롤백, 실패/설명 실패 후 재시도, 구버전 임시 파일 차단, 연속 편집 및 일반 생성 경로를 검사했습니다.
- 모바일 타입 검사·린트 및 전체 **126개 통과**. Android Expo 번들 생성 통과. 실기기 화면/터치, APK/iOS는 미검증입니다.
- 실제 `gpt-image-2.6-flare`로 합성 인물 PNG 1회 생성 후 머리 길이 편집 1회, 그 결과의 흑백 편집 1회를 실행했습니다. 모두 1024×1536 PNG였고 실제 API 사용료가 발생했습니다. 같은 남성·얼굴·청록색 옷·손·거울·배경·구도를 유지하며 머리가 짧아진 결과와 이어진 흑백 결과를 시각적으로 확인했습니다.
- 합성 이미지/검증 DB/스크립트/기록은 Git 제외 `tmp/request8-real-edit`에만 있습니다. 사용자 이미지와 개인 대화는 검증에 사용하지 않았습니다. 확인한 실제 이미지 사례는 위 두 편집이며, 생성형 편집은 요청 외 세부 선·질감의 픽셀 단위 동일성을 보증하지 않습니다.
- `m122_image_edit_instruction`은 jobs에 빈 문자열 기본값의 `revision_instruction`만 추가합니다. 개발 DB에 단일 쓰기 트랜잭션으로 적용했고 기존 19개 업무 테이블의 기존 열 전체 전후 해시가 동일했습니다. integrity_check / foreign_key_check / Alembic schema check 통과. 기존 기록을 초기화하거나 다른 DB에서 복사하지 않았습니다.
- 패키지/lockfile 변경 없음. 사용자 서버 및 다른 워크트리를 중지/재시작/변경하지 않았고 클라우드 접속·배포·병합·푸시하지 않았습니다.

## 실행

이 워크트리 DB의 이전은 적용되어 있습니다. 진행 중 작업이 끝난 뒤 기존 API 창과 worker 창을 각각 Ctrl+C로 종료하고 다음 명령을 **각각의 PowerShell 창**에서 실행합니다.

```powershell
cd C:\Users\smhrd1\.codex\worktrees\c719\maeum-latest
.\scripts\run-local-development.ps1 api
```

```powershell
cd C:\Users\smhrd1\.codex\worktrees\c719\maeum-latest
.\scripts\run-local-development.ps1 worker
```

Expo Go를 전체 새로고침합니다. Expo가 꺼져 있으면 같은 루트에서 `.\scripts\run-local-development.ps1 mobile`로 실행합니다. 감정 서버는 재시작할 필요가 없습니다. 다른 DB를 쓰는 환경에서는 backend 폴더에서 `.\.venv\Scripts\python.exe -m alembic upgrade head`가 먼저 필요합니다.

기존 4개 창/포트 실행법은 [로컬 개발 안내](LOCAL_DEVELOPMENT_2026_12_01.md)를 참고하세요. 종료는 각 창의 Ctrl+C, 재실행은 같은 명령입니다.

API 사용 근거: [OpenAI 이미지 편집 API](https://developers.openai.com/api/reference/python/resources/images/methods/edit), [GPT-Image-2.6 편집 지침](https://developers.openai.com/api/docs/guides/image-prompting?model=gpt-image-2.6). 해당 모델에서는 `input_fidelity`를 생략하고 원본 이미지와 보존/변경 지시를 함께 전달합니다.
