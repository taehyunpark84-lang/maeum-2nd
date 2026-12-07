import { Text, View } from "react-native";
import type { OnlineMessage } from "../../services/api";

const DAYS = ["일", "월", "화", "수", "목", "금", "토"];

function toDate(created: number) {
  // 서버는 초 단위로 보냅니다.
  return new Date(created * 1000);
}
function dayKey(created: number) {
  const d = toDate(created);
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}
/** 2026년 12월 3일 목요일 */
export function formatDay(created: number) {
  const d = toDate(created);
  return `${d.getFullYear()}년 ${d.getMonth() + 1}월 ${d.getDate()}일 ${DAYS[d.getDay()]}요일`;
}
/** 오후 3:05 */
export function formatTime(created: number) {
  const d = toDate(created);
  const h = d.getHours();
  const m = String(d.getMinutes()).padStart(2, "0");
  return `${h < 12 ? "오전" : "오후"} ${h % 12 === 0 ? 12 : h % 12}:${m}`;
}
/** 하루의 첫 메시지 id 목록. 이 메시지 위에 날짜를 한 번 보여 줍니다. */
export function firstOfDay(messages: OnlineMessage[]) {
  const ids = new Set<number>();
  let last = "";
  for (const message of messages) {
    if (!message.created) continue;
    const key = dayKey(message.created);
    if (key !== last) ids.add(message.id);
    last = key;
  }
  return ids;
}

const shadow = {
  textShadowColor: "#00000088",
  textShadowOffset: { width: 0, height: 1 },
  textShadowRadius: 2,
};

export function DayDivider({ created }: { created: number }) {
  return (
    <View
      accessibilityRole="header"
      style={{
        alignSelf: "center",
        marginVertical: 6,
        paddingHorizontal: 12,
        paddingVertical: 4,
        borderRadius: 12,
        backgroundColor: "#19302499",
      }}
    >
      <Text style={{ color: "white", fontSize: 12, fontWeight: "600" }}>
        {formatDay(created)}
      </Text>
    </View>
  );
}

export function MessageTime({
  created,
  align,
}: {
  created: number;
  align: "left" | "right";
}) {
  return (
    <Text
      style={{
        alignSelf: align === "right" ? "flex-end" : "flex-start",
        marginTop: 2,
        marginHorizontal: 6,
        color: "#FFFFFFE6",
        fontSize: 11,
        ...shadow,
      }}
    >
      {formatTime(created)}
    </Text>
  );
}
