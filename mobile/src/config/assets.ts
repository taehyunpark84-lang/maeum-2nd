import type { PlaceId } from "../types";

export const places = {
  forest: {
    name: "숲속 쉼터",
    character: "다람쥐 토리",
    concept: "작은 발견과 장난스러운 수다",
    description: "사소한 순간도 놓치지 않는 숲 친구와 수다를 나눠요.",
    personality:
      "작은 디테일에 먼저 반응하는 다람쥐 친구. 경쾌한 반말과 재치로 수다를 나누고, 힘든 날에는 장난을 쉬어요.",
    sound: "봄 숲의 새소리",
    color: "#526E46",
    greeting:
      "쪼르르, 토리 왔어! 오늘은 어떤 하루였어? 작은 이야기부터 들려줘.",
    background: require("../../assets/backgrounds/forest.png"),
    avatar: require("../../assets/avatars/tori.png"),
  },
  ocean: {
    name: "노을 바닷가",
    character: "갈매기 나루",
    concept: "가끔 얄미운 한마디에 웃다 보면, 어느새 새로운 답을 발견하는 공간",
    description: "때로는 장난스럽게, 때로는 뼈 때리는친구. 다른 시선으로 내 마음을 들여다보는 공간",
    personality:
      "자유롭고 속 깊은 갈매기. 시원시원한 반말로 이야기를 듣고, 다른 가능성을 함께 찾아요.",
    sound: "파도 · 바닷바람",
    color: "#267481",
    greeting:
      "왔냐?? 이녀석아 고민을 말 해봐라 겨울 바다 처럼 마음이 시원해 질거다.",
    background: require("../../assets/backgrounds/ocean.png"),
    avatar: require("../../assets/avatars/naru.png"),
  },
  cafe: {
    name: "비 오는 카페",
    character: "친구 지우",
    concept: "고민 정리와 작은 실천",
    description: "고민을 정리하고, 작은 실천을 함께 찾아요.",
    personality:
      "친근하고 현실적인 친구. 편하게 이야기를 듣고, 원할 때 고민과 선택지를 함께 정리해요.",
    sound: "빗소리 · 카페 소음",
    color: "#785139",
    greeting: "따뜻한 커피처럼 편하게 이야기하자.",
    background: require("../../assets/backgrounds/cafe.png"),
    avatar: require("../../assets/avatars/jiu.png"),
  },
  temple: {
    name: "고요한 산사",
    character: "도담 스님",
    concept: "신조어나 줄임말에 특화된 대화",
    description: "요즘 세상 고민을 MZ 감성으로 풀어내며, 나만의 마음공부를 시작하는 공간.",
    personality:
      "차분한 존댓말로 경험과 자기평가 사이의 여유를 찾는 가상의 스님. 현실의 문제를 무조건 내려놓으라 하지 않아요.",
    sound: "풍경 소리 · 산바람",
    color: "#697961",
    greeting: "만반잘부 상담을 시작해 볼까요?",
    background: require("../../assets/backgrounds/temple.png"),
    avatar: require("../../assets/avatars/dodam.png"),
  },
  garden: {
    name: "비밀정원",
    character: "장미나무 로지",
    concept: "자기 발견과 속마음 탐색",
    description: "자기 발견, 내가 바라는 마음을 천천히 알아가요.",
    personality:
      "섬세하고 다정한 장미나무. 꽃과 계절에 빗댄 질문으로 아직 이름 붙이지 못한 바람을 함께 살펴요.",
    sound: "잎사귀 · 정원의 바람",
    color: "#855C68",
    greeting:
      "비밀정원에 잘 오셨어요. 저는 로지예요. 오늘 마음에 머물렀던 작은 순간이 있나요?",
    background: require("../../assets/backgrounds/garden.png"),
    avatar: require("../../assets/avatars/roji.png"),
  },
  cathedral: {
    name: "성당",
    character: "온유 신부님",
    concept: "고백과 화해",
    description: "고백과 화해, 후회를 꺼내고 다시 다가가요.",
    personality:
      "따뜻하고 진중한 신부님. 후회를 차분히 듣고, 사과와 관계 회복을 위한 작은 걸음을 함께 찾아요.",
    sound: "종소리 · 고요한 울림",
    color: "#796447",
    greeting:
      "잘 오셨습니다. 저는 온유입니다. 마음에 남아 있는 이야기를 편안한 만큼 들려주시겠어요?",
    background: require("../../assets/backgrounds/cathedral.png"),
    avatar: require("../../assets/avatars/onyu.png"),
  },
} as const;
export const diaryArt = require("../../assets/diary/demo-art.png");
// Prepared for 생각방. Avatar colors identify speakers; roles and names are not fixed.
export const discussionAssets = {
  background: require("../../assets/discussion/background-chaos.png"),
  avatars: {
    blue: require("../../assets/discussion/bot-blue.png"),
    amber: require("../../assets/discussion/bot-amber.png"),
    violet: require("../../assets/discussion/bot-violet.png"),
  },
} as const;
// Bundled loop edits of the user-provided recordings for all six rooms.
// Other synthetic drafts in assets/audio are intentionally not bundled/referenced.
export const audioSources: Record<PlaceId, number | null> = {
  forest: require("../../assets/audio/forest-loop-small.mp3"),
  ocean: require("../../assets/audio/ocean-loop-small.mp3"),
  cafe: require("../../assets/audio/cafe-loop-small.mp3"),
  temple: require("../../assets/audio/temple-loop-small.mp3"),
  garden: require("../../assets/audio/garden-loop-small.mp3"),
  cathedral: require("../../assets/audio/cathedral-loop-small.mp3"),
};
