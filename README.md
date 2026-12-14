# 작품피드 다람쥐 스티커 댓글 (사람 글 댓글 → 캐릭터 스티커만)

2026-12-14 통합 작업의 출처는 로컬 `D:\maeum-2nd최종-main (2)`입니다. 실행·검증·보존 사항은 [통합 환경 안내](docs/FINAL_INTEGRATION_2026_12_14.md)를 확인하세요. 아래는 팀원이 제공한 스티커 기능 설명입니다.

## 파일별 역할
| 파일 | 역할 |
|---|---|
| mobile/assets/stickers/*.png | 다람쥐 스티커 이미지 22종 (투명 배경) |
| mobile/src/config/squirrelStickers.ts | 스티커 ID 22종 목록, 이름, 이미지 연결 |
| mobile/src/features/online/SquirrelSticker.tsx | 스티커 고르는 화면(SquirrelStickerPicker)과 댓글에 스티커를 보여주는 부분(SquirrelStickerComment) |
| mobile/src/features/online/CommunityFeed.tsx | 온라인 작품피드. 텍스트 입력창 대신 스티커 선택으로 댓글 등록 (submitComment에서 스티커 ID만 허용) |
| mobile/src/features/App.tsx | 로컬 시연용 피드. 같은 스티커 선택 방식 사용 (전체 파일이라 시연 피드 외 다른 코드도 포함됨) |
| backend/app/community.py | 댓글 API. CommentInput 검증에서 22종 스티커 ID만 받고 일반 글은 거부 |
| backend/tests/test_community.py, mobile/tests/squirrelStickers.test.ts | 테스트 |

## 지금 작업본에 옮길 때 주의
- community.py, CommunityFeed.tsx, App.tsx는 파일 전체라서 통째로 덮으면 지금 작업본의 다른 수정이 사라질 수 있어요.
  스티커 관련 부분(CommentInput 검증, import, 댓글 입력 영역)만 골라 붙이는 걸 추천합니다.
- squirrelStickers.ts, SquirrelSticker.tsx, stickers 폴더는 새 파일이라 그대로 복사하면 됩니다.
- 예전에 글로 저장된 댓글은 그대로 글로 표시됩니다.
