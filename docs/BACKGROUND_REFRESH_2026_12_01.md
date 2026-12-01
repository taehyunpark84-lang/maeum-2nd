# 채팅방 배경 photoreal-v1 — 2026-12-01

## 적용 범위

기존 숲/바다/카페/산사/정원/성당 이미지를 편집 대상으로 built-in `image_gen`으로 새 이미지 6장을 생성했습니다. 원래 카메라 시점, 주요 객체의 위치와 구도, 세로 비율을 최대한 유지하면서 소재의 미세 질감·실제 광원·반사·그림자·공간감을 개선했습니다. 필터나 CSS 효과로 대체하지 않았습니다.

새 이미지: `mobile/assets/backgrounds/photoreal-v1/{forest,ocean,cafe,temple,garden,cathedral}.png`.

원본 이미지: `mobile/assets/backgrounds/{forest,ocean,cafe,temple,garden,cathedral}.png`. **원본 6개를 덮어쓰거나 이동하지 않았으며 작업 시작 SHA256과 동일합니다.** 특히 정원/성당의 원본도 모바일 assets에 그대로 보존했습니다.

앱 소스의 변경은 다음뿐입니다.

- `mobile/src/config/chatBackgrounds.ts`: 새 배경 공통 정적 require 맵.
- `mobile/src/features/Chat.tsx`: 로컬 채팅의 배경 source와 import.
- `mobile/src/features/online/OnlineChat.tsx`: API 채팅의 배경 source와 import.
- `mobile/src/features/online/AuthScreen.tsx`: 로그인·회원가입 배경에 같은 새 숲 이미지 연결.
- `mobile/src/features/PlaceCards.tsx`: 여섯 공간 선택·소개 카드에 같은 새 배경 연결.
- `mobile/src/features/App.tsx`: 로컬 시작 화면과 공간 소개 미리보기에 같은 새 배경 연결.

후속 사용자 요청에 따라 로그인·공간 소개/선택 화면에도 같은 새 이미지의 적용 범위를 확장했습니다. 음원 썸네일의 `places.*.background`는 원래 이미지를 유지합니다. 프로필·채팅 말풍선·버튼·오디오·빛 효과의 강도/속도/동작·AI·8개 동시 그림 작업·DB는 변경하지 않았습니다. 원복 시에는 아래 공통 맵의 6개 경로만 바꾸면 확장한 화면까지 함께 복원됩니다.

## 원래 배경으로 복원

사용자가 원래 배경으로 되돌리기를 요청하면 `mobile/src/config/chatBackgrounds.ts`의 **6개 require 경로에서 `photoreal-v1/`만 제거**합니다.

예:

```typescript
// 새 배경
forest: require("../../assets/backgrounds/photoreal-v1/forest.png"),
// 원래 배경
forest: require("../../assets/backgrounds/forest.png"),
```

ocean/cafe/temple/garden/cathedral도 같은 방식입니다. UI 로직·DB·설정 변경이나 자산 복구 다운로드는 필요하지 않습니다. 새 버전 파일도 남겨두면 다시 적용할 수 있습니다. 원복 시 원본 해시는 아래 manifest의 original.sha256과 비교합니다. git reset/checkout으로 전체 파일을 되돌리면 앞선 기능 수정까지 잃을 수 있으므로 사용하지 않습니다.

## 생성 기록과 이미지 검토

- 최종 프롬프트 6개, 편집 대상, 생성 결과 출처: `mobile/assets/backgrounds/photoreal-v1/generation-prompts.json`.
- 원본/새 파일의 크기·해시·경로: 같은 폴더의 `manifest.json`.
- 숲: 벤치·담요·책·랜턴·나무·폭포/개울·흙길 위치를 유지하고 목재·니트·바위·물의 질감과 수관 사이 햇빛 개선.
- 바다: 소나무 가지·해·등대·목재 난간·해안 산책로 구도 유지, 물결·암석·목재와 노을 반사 개선.
- 카페: 창가·빗방울·탁자·의자·컵·꽃·조명·먼 타워 구도 유지, 목재와 유리/비의 질감, 따뜻한 실내광과 푸른 외부광 개선.
- 산사: 처마·기둥·풍경·산 능선·사찰·석계단·마루/난간 유지, 목재/단청의 재질·안개·아침빛 개선.
- 정원: 돌 아치·좌측 장미·담쟁이·돌길 형태 유지, 꽃잎/잎/풍화된 돌의 질감과 역광 개선.
- 성당: 기둥·아치·창·좌석·중앙 통로·제대/십자가 위치 유지, 석재/목재 질감과 스테인드글라스 빛·광선 개선.

6개 모두 직접 열어 원본과 시각 비교했습니다. 인물/동물을 합성하지 않았습니다. 원본과 해상도가 같으며 카페만 생성 결과가 941×1671로 원본 941×1672보다 세로 1픽셀 작습니다(종횡비 차이 약 0.06%). 정원·성당은 기존 1086×1448(3:4)을 그대로 유지합니다. 생성 이미지를 다시 자르거나 늘리거나 보정하지 않고 복사해 사용했습니다.

## 검증과 실행

검증 결과는 PROGRESS.md의 해당 날짜 배경 항목에 기록합니다. 실제 휴대폰 렌더링·빛 효과와의 체감 조합·iOS는 사용자의 기기에서 추가 확인이 필요합니다.

기존 Expo Go 프로젝트를 다시 불러와 각 공간에 입장하고 설정의 ‘배경만 보기’로 확인할 수 있습니다. 새 자산이 캐시에 남으면 Expo 창에서 Ctrl+C 후 다음 명령으로 다시 실행합니다.

```powershell
cd C:\dev\maeum-development
.\scripts\run-local-development.ps1 mobile
```

이번 배경 변경에는 API·worker·감정모델 재시작이나 DB 마이그레이션이 필요하지 않습니다. 사용자 실행 서버는 임의로 중지/재시작하지 않았습니다. main 병합·푸시·배포도 실행하지 않았습니다.
