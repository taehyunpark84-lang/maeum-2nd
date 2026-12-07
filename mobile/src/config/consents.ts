/**
 * 회원 동의 항목과 문구(초안).
 * ⚠️ 실제 서비스 전에 학교·기관 담당자나 법률 검토를 받아 문구를 확정하세요.
 * 문구를 크게 바꾸면 서버 backend/app/consents.py의 CONSENT_VERSION도 함께 올리세요
 * (기존 회원은 다음 로그인 때 다시 동의 화면을 봅니다).
 */
export type ConsentItem =
  | "age14"
  | "terms"
  | "privacy"
  | "sensitive"
  | "counseling_alert";

export type ConsentState = Record<ConsentItem, boolean>;

export const CONSENT_ITEMS: {
  key: ConsentItem;
  required: boolean;
  title: string;
  body: string;
}[] = [
  {
    key: "age14",
    required: true,
    title: "만 14세 이상입니다",
    body: "만 14세 미만은 법정대리인(보호자)의 동의가 있어야 가입할 수 있어요. 현재는 만 14세 이상만 가입할 수 있습니다.",
  },
  {
    key: "terms",
    required: true,
    title: "서비스 이용약관 동의",
    body: [
      "• MIRROR:ME는 AI 캐릭터와의 대화, 감정 기록, 그림일기, 감정회의, 작품 공유, 상담 연결 기능을 제공합니다.",
      "• AI의 답변과 감정 판단은 참고용이며 의학적 진단이나 치료를 대신하지 않습니다.",
      "• 위급한 상황에서는 앱 안내와 함께 119·112·109 등 긴급 연락처를 이용해 주세요.",
      "• 다른 사람을 해치거나 불쾌하게 하는 게시물·댓글은 삭제될 수 있습니다.",
    ].join("\n"),
  },
  {
    key: "privacy",
    required: true,
    title: "개인정보 수집·이용 동의",
    body: [
      "• 수집 항목: 아이디, 비밀번호(암호화 저장), 닉네임, 성별, 대화 내용, 그림일기·시, 감정회의 기록, 게시물·댓글",
      "• 이용 목적: 회원 관리, AI 대화·그림 생성, 감정 기록·리포트 제공, 서비스 개선",
      "• AI 처리: 대화와 그림 요청 내용은 답변·그림 생성을 위해 외부 AI 서비스(OpenAI, 미국)로 전송되어 처리됩니다.",
      "• 보관 기간: 회원 탈퇴 또는 삭제 요청 시까지. 대화·작품은 앱에서 직접 삭제할 수 있습니다.",
      "• 대화를 지워도 감정 리포트용 감정 기록은 남으며, 내 감정 리포트에서 따로 지울 수 있습니다.",
      "• 동의를 거부할 수 있으나, 거부하면 서비스를 이용할 수 없습니다.",
    ].join("\n"),
  },
  {
    key: "sensitive",
    required: true,
    title: "민감정보(감정·마음 상태) 처리 동의",
    body: [
      "• 처리 항목: 대화에서 판단한 감정(기쁨·분노·상처·슬픔·당황·불안), 감정 점수, 마음 상태와 관련된 대화 내용",
      "• 이용 목적: 대화 감정에 맞춘 답변, 감정을 반영한 그림, 감정 달력·리포트, 위험 신호가 보일 때 안전 안내",
      "• 보관 기간: 회원 탈퇴 또는 삭제 요청 시까지. 대화를 지워도 감정 기록(날짜·감정 이름)은 리포트를 위해 남고, 내 감정 리포트의 '감정 기록 모두 지우기'로 지울 수 있습니다.",
      "• 감정 정보는 본인의 동의 없이 다른 사람이나 기관에 제공하지 않습니다(법령에 따른 경우 제외).",
      "• 동의를 거부할 수 있으나, 감정 분석이 서비스의 핵심이라 거부하면 서비스를 이용할 수 없습니다.",
    ].join("\n"),
  },
  {
    key: "counseling_alert",
    required: false,
    title: "(선택) 상담 추천 알림 받기",
    body: [
      "• 슬픔·상처·불안·분노 같은 마음이 14일 연속으로 이어지거나 30일 안에 14번 이상 보이면 전문 상담사와의 대화를 권하는 알림을 보내요.",
      "• 알림은 나에게만 보이며 상담사·기관에 자동으로 전달되지 않습니다. 상담 연결은 내가 직접 신청할 때만 이루어져요.",
      "• 동의하지 않아도 서비스를 이용할 수 있고, 내 정보에서 언제든 켜고 끌 수 있어요.",
    ].join("\n"),
  },
];

export const emptyConsents = (): ConsentState => ({
  age14: false,
  terms: false,
  privacy: false,
  sensitive: false,
  counseling_alert: false,
});

export const requiredAgreed = (state: ConsentState) =>
  CONSENT_ITEMS.every((item) => !item.required || state[item.key]);
