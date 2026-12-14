export type SquirrelStickerId =
  | "listen"
  | "agree"
  | "my_word"
  | "typing"
  | "you_can"
  | "okay"
  | "oh_no"
  | "huh"
  | "understood"
  | "too_much"
  | "boil"
  | "not_that"
  | "tears"
  | "upset"
  | "tired"
  | "gasp"
  | "love"
  | "best"
  | "relieved"
  | "heart"
  | "well_done"
  | "nice";

export type SquirrelStickerItem = {
  id: SquirrelStickerId;
  label: string;
};

export const squirrelStickers: readonly SquirrelStickerItem[] = [
  { id: "listen", label: "경청" },
  { id: "agree", label: "마자 마자" },
  { id: "my_word", label: "내말이" },
  { id: "typing", label: "RGRG" },
  { id: "you_can", label: "그럴 수 있지" },
  { id: "okay", label: "답답" },
  { id: "oh_no", label: "맙소사" },
  { id: "huh", label: "엥...?" },
  { id: "understood", label: "그랬구나..." },
  { id: "too_much", label: "너무해따!" },
  { id: "boil", label: "부글부글" },
  { id: "not_that", label: "그건 아니지!!" },
  { id: "tears", label: "눈물" },
  { id: "upset", label: "속상해 징짜" },
  { id: "tired", label: "힘들었지?" },
  { id: "gasp", label: "호곡-!" },
  { id: "love", label: "꾹♥" },
  { id: "best", label: "최고다..." },
  { id: "relieved", label: "다행이야" },
  { id: "heart", label: "하트" },
  { id: "well_done", label: "잘됐다!!" },
  { id: "nice", label: "조씁니다" },
];

const stickerIdSet = new Set<string>(squirrelStickers.map((item) => item.id));

export function isSquirrelStickerId(value: string): value is SquirrelStickerId {
  return stickerIdSet.has(value);
}

export function squirrelStickerLabel(id: SquirrelStickerId): string {
  return squirrelStickers.find((item) => item.id === id)?.label ?? "다람쥐";
}
