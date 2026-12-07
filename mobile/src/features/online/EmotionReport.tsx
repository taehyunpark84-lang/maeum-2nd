import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Modal,
  Pressable,
  ScrollView,
  Text,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import Svg, { Line, Polygon, Text as SvgText } from "react-native-svg";
import { IconButton } from "../../components/ui";
import { api } from "../../services/api";

/**
 * 내 감정 리포트: 달력(매일) + 육각형(하루·한 달).
 * 확정된 감정만 들어가요: 모델과 챗봇이 같은 감정으로 판단했거나, 사용자가 맞다고 답한 감정.
 * 달력 칸에는 그날 처음 감정이, 대화 중 바뀌었으면 마지막 감정도 함께 보여요.
 */
export const EMOTIONS = [
  "기쁨",
  "분노",
  "상처",
  "슬픔",
  "당황",
  "불안",
] as const;
export type Emotion = (typeof EMOTIONS)[number];
export const EMOTION_STYLE: Record<Emotion, { emoji: string; color: string }> =
  {
    기쁨: { emoji: "😊", color: "#E2B13C" },
    분노: { emoji: "😠", color: "#D05A4A" },
    상처: { emoji: "💔", color: "#C2729F" },
    슬픔: { emoji: "😢", color: "#5B8DC9" },
    당황: { emoji: "😳", color: "#E08F45" },
    불안: { emoji: "😟", color: "#8A79C0" },
  };

type Counts = Record<Emotion, number>;
type ReportDay = {
  date: string;
  first: Emotion[];
  last: Emotion[];
  changed: boolean;
  counts: Counts;
};
type Report = {
  month: string;
  days: ReportDay[];
  month_counts: Counts;
  total: number;
  top: Emotion | null;
};

const GREEN = "#526E46";
const pad = (n: number) => String(n).padStart(2, "0");
const monthKey = (y: number, m: number) => `${y}-${pad(m)}`;
function todayKST() {
  const now = new Date(Date.now() + 9 * 3600 * 1000);
  return {
    y: now.getUTCFullYear(),
    m: now.getUTCMonth() + 1,
    date: now.toISOString().slice(0, 10),
  };
}
const label = (list: Emotion[]) =>
  list.map((e) => `${EMOTION_STYLE[e].emoji} ${e}`).join(" · ");

export default function EmotionReport({ onClose }: { onClose: () => void }) {
  const today = useMemo(() => todayKST(), []);
  const [ym, setYm] = useState({ y: today.y, m: today.m });
  const [report, setReport] = useState<Report | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const requestSequence = useRef(0);
  const load = useCallback(async () => {
    const sequence = ++requestSequence.current;
    setLoading(true);
    setError("");
    try {
      const value = await api<Report>(
        `/reports/emotions?month=${monthKey(ym.y, ym.m)}`,
      );
      if (sequence !== requestSequence.current) return;
      setReport(value);
      const days = value.days.map((d) => d.date);
      setSelected(
        days.includes(today.date)
          ? today.date
          : (days[days.length - 1] ?? null),
      );
    } catch (e) {
      if (sequence !== requestSequence.current) return;
      setError(e instanceof Error ? e.message : "리포트를 불러오지 못했어요.");
    } finally {
      if (sequence === requestSequence.current) setLoading(false);
    }
  }, [ym, today.date]);
  useEffect(() => {
    const timer = setTimeout(() => void load(), 0);
    return () => clearTimeout(timer);
  }, [load]);

  function confirmClear() {
    Alert.alert(
      "감정 기록 지우기",
      "지금까지 쌓인 감정 달력과 육각형 기록을 모두 지울까요? 대화와 작품은 그대로 남고, 지운 기록은 되돌릴 수 없어요.",
      [
        { text: "취소", style: "cancel" },
        {
          text: "모두 지우기",
          style: "destructive",
          onPress: () =>
            void api("/reports/emotions", "DELETE")
              .then(load)
              .catch((e: unknown) =>
                Alert.alert(
                  "지우지 못했어요",
                  e instanceof Error
                    ? e.message
                    : "잠시 후 다시 시도해 주세요.",
                ),
              ),
        },
      ],
    );
  }

  const isCurrentMonth = ym.y === today.y && ym.m === today.m;
  const move = (step: number) =>
    setYm(({ y, m }) => {
      const index = y * 12 + (m - 1) + step;
      return { y: Math.floor(index / 12), m: (index % 12) + 1 };
    });
  const byDate = new Map(report?.days.map((d) => [d.date, d]) ?? []);
  const day = selected ? byDate.get(selected) : undefined;

  return (
    <Modal animationType="slide" onRequestClose={onClose}>
      <SafeAreaView style={{ flex: 1, backgroundColor: "#F7F4ED" }}>
        <View
          style={{
            flexDirection: "row",
            alignItems: "center",
            padding: 16,
            gap: 12,
          }}
        >
          <Text
            accessibilityRole="header"
            style={{
              flex: 1,
              fontSize: 22,
              fontWeight: "700",
              color: "#263D2D",
            }}
          >
            내 감정 리포트
          </Text>
          <IconButton name="close" label="닫기" onPress={onClose} />
        </View>
        <ScrollView
          contentContainerStyle={{ padding: 16, paddingTop: 0, gap: 16 }}
        >
          <View
            style={{
              flexDirection: "row",
              alignItems: "center",
              justifyContent: "center",
              gap: 16,
            }}
          >
            <IconButton
              name="chevron-back"
              label="이전 달"
              onPress={() => move(-1)}
            />
            <Text style={{ fontSize: 18, fontWeight: "700", color: "#222922" }}>
              {ym.y}년 {ym.m}월
            </Text>
            <IconButton
              name="chevron-forward"
              label="다음 달"
              disabled={isCurrentMonth}
              onPress={() => move(1)}
            />
          </View>

          {loading ? (
            <ActivityIndicator style={{ marginTop: 40 }} />
          ) : error ? (
            <Card>
              <Text style={{ color: "#222922" }}>{error}</Text>
            </Card>
          ) : report ? (
            <>
              <Card>
                <Calendar
                  y={ym.y}
                  m={ym.m}
                  byDate={byDate}
                  selected={selected}
                  today={today.date}
                  onSelect={setSelected}
                />
                <Legend />
              </Card>

              <Card>
                {day ? (
                  <>
                    <Text style={titleStyle}>
                      {Number(day.date.slice(5, 7))}월{" "}
                      {Number(day.date.slice(8, 10))}일의 마음
                    </Text>
                    {day.changed ? (
                      <View style={{ gap: 6 }}>
                        <Row name="처음 감정" value={label(day.first)} />
                        <Row name="마지막 감정" value={label(day.last)} />
                        <Text style={{ fontSize: 13, color: "#687168" }}>
                          대화를 나누는 동안 마음이 바뀌었어요.
                        </Text>
                      </View>
                    ) : (
                      <Row name="오늘의 감정" value={label(day.first)} />
                    )}
                    <Hexagon counts={day.counts} />
                  </>
                ) : (
                  <Text style={{ color: "#687168", textAlign: "center" }}>
                    {report.days.length
                      ? "달력에서 날짜를 눌러 그날의 마음을 볼 수 있어요."
                      : "이번 달에는 아직 기록된 감정이 없어요.\n대화방에서 이야기를 나누면 여기에 쌓여요."}
                  </Text>
                )}
              </Card>

              <Card>
                <Text style={titleStyle}>{ym.m}월의 감정 육각형</Text>
                {report.total ? (
                  <>
                    <Text style={{ fontSize: 14, color: "#3B463B" }}>
                      이번 달 가장 많이 느낀 감정은{" "}
                      <Text style={{ fontWeight: "700" }}>
                        {report.top && label([report.top])}
                      </Text>
                      {report.top
                        ? ` (${report.month_counts[report.top]}번)`
                        : ""}
                      이에요.
                    </Text>
                    <Hexagon counts={report.month_counts} />
                    <View
                      style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}
                    >
                      {EMOTIONS.map((e) => (
                        <Text
                          key={e}
                          style={{ fontSize: 13, color: "#3B463B" }}
                        >
                          {EMOTION_STYLE[e].emoji} {e} {report.month_counts[e]}
                        </Text>
                      ))}
                    </View>
                  </>
                ) : (
                  <Text style={{ color: "#687168" }}>아직 기록이 없어요.</Text>
                )}
              </Card>

              <Text style={{ fontSize: 12, lineHeight: 18, color: "#8A918A" }}>
                감정 모델과 챗봇이 같은 감정으로 판단했거나, 챗봇이 물어봤을 때
                내가 맞다고 답한 감정만 기록돼요. 대화를 지워도 감정 기록은
                남아요.
              </Text>
              <Pressable
                accessibilityRole="button"
                onPress={confirmClear}
                style={{
                  alignSelf: "center",
                  minHeight: 44,
                  justifyContent: "center",
                  paddingHorizontal: 12,
                }}
              >
                <Text
                  style={{
                    fontSize: 13,
                    color: "#B4483F",
                    textDecorationLine: "underline",
                  }}
                >
                  감정 기록 모두 지우기
                </Text>
              </Pressable>
            </>
          ) : null}
        </ScrollView>
      </SafeAreaView>
    </Modal>
  );
}

const titleStyle = {
  fontSize: 17,
  fontWeight: "700" as const,
  color: "#263D2D",
};

function Card({ children }: React.PropsWithChildren) {
  return (
    <View
      style={{
        backgroundColor: "#FFFCF7",
        borderRadius: 22,
        padding: 16,
        gap: 12,
      }}
    >
      {children}
    </View>
  );
}

function Row({ name, value }: { name: string; value: string }) {
  return (
    <View style={{ flexDirection: "row", gap: 10 }}>
      <Text style={{ width: 80, fontSize: 14, color: "#687168" }}>{name}</Text>
      <Text
        style={{ flex: 1, fontSize: 15, color: "#222922", fontWeight: "600" }}
      >
        {value}
      </Text>
    </View>
  );
}

function Legend() {
  return (
    <View
      style={{
        flexDirection: "row",
        flexWrap: "wrap",
        justifyContent: "center",
        gap: 10,
      }}
    >
      {EMOTIONS.map((e) => (
        <Text key={e} style={{ fontSize: 12, color: "#555E55" }}>
          {EMOTION_STYLE[e].emoji} {e}
        </Text>
      ))}
    </View>
  );
}

function Calendar({
  y,
  m,
  byDate,
  selected,
  today,
  onSelect,
}: {
  y: number;
  m: number;
  byDate: Map<string, ReportDay>;
  selected: string | null;
  today: string;
  onSelect: (date: string) => void;
}) {
  const firstWeekday = new Date(Date.UTC(y, m - 1, 1)).getUTCDay();
  const daysInMonth = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const cells: (number | null)[] = [
    ...Array<null>(firstWeekday).fill(null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ];
  while (cells.length % 7) cells.push(null);
  return (
    <View>
      <View style={{ flexDirection: "row" }}>
        {["일", "월", "화", "수", "목", "금", "토"].map((w, i) => (
          <Text
            key={w}
            style={{
              flex: 1,
              textAlign: "center",
              fontSize: 12,
              paddingVertical: 6,
              color: i === 0 ? "#C0504A" : i === 6 ? "#4F7BB8" : "#687168",
            }}
          >
            {w}
          </Text>
        ))}
      </View>
      <View style={{ flexDirection: "row", flexWrap: "wrap" }}>
        {cells.map((n, i) => {
          if (!n)
            return <View key={i} style={{ width: "14.28%", height: 62 }} />;
          const date = `${y}-${pad(m)}-${pad(n)}`;
          const d = byDate.get(date);
          const isSelected = date === selected;
          return (
            <Pressable
              key={i}
              accessibilityRole="button"
              accessibilityLabel={
                d
                  ? `${n}일, 처음 ${d.first.join(", ")}${d.changed ? `, 마지막 ${d.last.join(", ")}` : ""}`
                  : `${n}일, 기록 없음`
              }
              accessibilityState={{ selected: isSelected }}
              disabled={!d}
              onPress={() => onSelect(date)}
              style={{
                width: "14.28%",
                height: 62,
                alignItems: "center",
                paddingTop: 4,
                borderRadius: 12,
                backgroundColor: isSelected
                  ? "#E7EEE2"
                  : d
                    ? EMOTION_STYLE[d.first[0]].color + "1F"
                    : "transparent",
              }}
            >
              <Text
                style={{
                  fontSize: 12,
                  color: date === today ? GREEN : "#555E55",
                  fontWeight: date === today ? "700" : "400",
                }}
              >
                {n}
              </Text>
              {d ? (
                <View style={{ flexDirection: "row", alignItems: "center" }}>
                  <Text style={{ fontSize: d.changed ? 15 : 20 }}>
                    {EMOTION_STYLE[d.first[0]].emoji}
                  </Text>
                  {d.changed ? (
                    <>
                      <Text style={{ fontSize: 9, color: "#8A918A" }}>›</Text>
                      <Text style={{ fontSize: 15 }}>
                        {EMOTION_STYLE[d.last[0]].emoji}
                      </Text>
                    </>
                  ) : null}
                </View>
              ) : null}
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

/** 6감정 육각형(레이더) 그래프. 가장 많은 감정이 바깥 끝에 닿아요. */
export function Hexagon({
  counts,
  size = 260,
}: {
  counts: Counts;
  size?: number;
}) {
  const c = size / 2;
  const r = size / 2 - 42;
  const max = Math.max(1, ...EMOTIONS.map((e) => counts[e] || 0));
  const point = (i: number, ratio: number) => {
    const angle = -Math.PI / 2 + (i * Math.PI) / 3;
    return [c + Math.cos(angle) * r * ratio, c + Math.sin(angle) * r * ratio];
  };
  const ring = (ratio: number) =>
    EMOTIONS.map((_, i) => point(i, ratio).join(",")).join(" ");
  const data = EMOTIONS.map((e, i) =>
    point(i, Math.max(0.04, (counts[e] || 0) / max)).join(","),
  ).join(" ");
  return (
    <View
      style={{ alignItems: "center" }}
      accessibilityLabel={
        "감정 육각형: " +
        EMOTIONS.map((e) => `${e} ${counts[e] || 0}번`).join(", ")
      }
    >
      <Svg width={size} height={size}>
        {[1, 0.66, 0.33].map((ratio) => (
          <Polygon
            key={ratio}
            points={ring(ratio)}
            fill={ratio === 1 ? "#F3F1EA" : "none"}
            stroke="#DAD6CB"
            strokeWidth={1}
          />
        ))}
        {EMOTIONS.map((_, i) => {
          const [x, y] = point(i, 1);
          return <Line key={i} x1={c} y1={c} x2={x} y2={y} stroke="#DAD6CB" />;
        })}
        <Polygon
          points={data}
          fill="#526E4659"
          stroke={GREEN}
          strokeWidth={2}
          strokeLinejoin="round"
        />
        {EMOTIONS.map((e, i) => {
          const [x, y] = point(i, 1.22);
          return (
            <SvgText
              key={e}
              x={x}
              y={y + 4}
              fontSize={13}
              fontWeight="600"
              fill={EMOTION_STYLE[e].color}
              textAnchor="middle"
            >
              {`${e} ${counts[e] || 0}`}
            </SvgText>
          );
        })}
      </Svg>
    </View>
  );
}
