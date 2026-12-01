import type { PlaceId } from "../types";

// 채팅방·로그인·공간 소개/선택에 공통 사용합니다. 소리 썸네일은 기존 places 이미지를 유지합니다.
// 원본 복원: 아래 6개 경로에서 photoreal-v1/만 제거합니다. 원본 파일은 덮어쓰지 않습니다.
export const chatBackgrounds: Record<PlaceId, number> = {
  forest: require("../../assets/backgrounds/photoreal-v1/forest.png"),
  ocean: require("../../assets/backgrounds/photoreal-v1/ocean.png"),
  cafe: require("../../assets/backgrounds/photoreal-v1/cafe.png"),
  temple: require("../../assets/backgrounds/photoreal-v1/temple.png"),
  garden: require("../../assets/backgrounds/photoreal-v1/garden.png"),
  cathedral: require("../../assets/backgrounds/photoreal-v1/cathedral.png"),
};
