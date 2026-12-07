import { Text, View } from "react-native";
import type { EmotionInfo } from "../../services/api";

const STATUS: Partial<Record<EmotionInfo["status"], string>> = {
  agreed: "모델·챗봇 일치",
  asked: "챗봇이 확인 중",
  answer: "확인 질문에 대한 대답",
  user_confirmed: "사용자가 확인",
  user_denied: "사용자가 아니라고 함",
  no_answer: "확인 대답 없음",
  disagree: "모델·챗봇 판단 다름",
  gpt_unclear: "챗봇 판단 보류",
};

/** 사용자 말풍선 아래 감정 점수. 점수는 서버가 70% 이상일 때만 보냅니다. */
export default function EmotionTag({ emotion }: { emotion?: EmotionInfo | null }) {
  if (!emotion) return null;
  const finals = emotion.finals?.length
    ? emotion.finals
    : (emotion.final ?? "").split(",").filter(Boolean);
  const confirmed =
    finals.length > 0 &&
    (emotion.status === "agreed" ||
      emotion.status === "user_confirmed" ||
      emotion.status === "answer");
  if (!emotion.model && !confirmed) return null;
  const others = emotion.model
    ? (Object.entries(emotion.model.scores) as [string, number][])
        .sort((a, b) => b[1] - a[1])
        .slice(1, 3)
        .map(([name, value]) => `${name} ${value}%`)
        .join(" · ")
    : "";
  const status = STATUS[emotion.status];
  const parts = emotion.model?.parts ?? [];
  return (
    <View
      accessibilityLabel="감정 분석 결과"
      style={{
        alignSelf: "flex-end",
        marginTop: 4,
        paddingHorizontal: 10,
        paddingVertical: 4,
        borderRadius: 12,
        backgroundColor: "#19302499",
        maxWidth: "90%",
      }}
    >
      {emotion.model && (
        <Text style={{ color: "white", fontSize: 12, fontWeight: "700" }}>
          {emotion.model.emotion} {emotion.model.percent}%
          {others ? (
            <Text style={{ fontWeight: "400", color: "#FFFFFFCC" }}>
              {"  "}
              {others}
            </Text>
          ) : null}
        </Text>
      )}
      {parts.length > 1 && (
        <Text style={{ color: "#FFFFFFCC", fontSize: 11 }}>
          문장별: {parts.map((p) => `${p.emotion} ${p.percent}%`).join(" · ")}
        </Text>
      )}
      {(status || confirmed) && (
        <Text style={{ color: "#FFFFFFCC", fontSize: 11 }}>
          {status}
          {confirmed ? ` → ${finals.join(" · ")}` : ""}
          {emotion.gpt && emotion.status !== "agreed"
            ? ` (챗봇: ${emotion.gpt.split(",").join("·")})`
            : ""}
        </Text>
      )}
    </View>
  );
}
