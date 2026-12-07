import { Pressable, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";

/**
 * 앱 하단 탭바 (모든 화면 공용).
 * 탭 이름·아이콘·순서는 여기 한 곳에서만 고치면 대화방·감정회의 등 모든 화면에 똑같이 반영됩니다.
 */
export type MainTabKey =
  | "places"
  | "discussion"
  | "feed"
  | "counseling"
  | "gallery"
  | "me";

export const MAIN_TABS: readonly {
  key: MainTabKey;
  label: string;
  icon: React.ComponentProps<typeof Ionicons>["name"];
}[] = [
  { key: "places", label: "대화방", icon: "leaf-outline" },
  { key: "discussion", label: "감정회의", icon: "chatbubbles-outline" },
  { key: "feed", label: "작품피드", icon: "heart-outline" },
  { key: "counseling", label: "상담", icon: "people-outline" },
  { key: "gallery", label: "갤러리", icon: "images-outline" },
  { key: "me", label: "내 정보", icon: "person-outline" },
];

const ACTIVE = "#526E46";
const INACTIVE = "#687168";

export default function MainTabBar({
  active,
  onSelect,
  badges,
}: {
  active: MainTabKey;
  onSelect: (tab: MainTabKey) => void;
  /** 빨간 점을 띄울 탭 (예: 상담 추천이 있을 때 counseling) */
  badges?: Partial<Record<MainTabKey, boolean>>;
}) {
  return (
    <View
      accessibilityRole="tablist"
      style={{
        flexDirection: "row",
        paddingHorizontal: 2,
        paddingVertical: 8,
        backgroundColor: "#FFFCF7",
      }}
    >
      {MAIN_TABS.map((tab) => {
        const selected = tab.key === active;
        return (
          <Pressable
            key={tab.key}
            accessibilityRole="tab"
            accessibilityLabel={
              badges?.[tab.key] ? `${tab.label}, 새 알림` : tab.label
            }
            accessibilityState={{ selected }}
            style={{
              flex: 1,
              minHeight: 56,
              alignItems: "center",
              justifyContent: "center",
              gap: 4,
            }}
            onPress={() => {
              if (!selected) onSelect(tab.key);
            }}
          >
            <View>
              <Ionicons
                name={tab.icon}
                size={22}
                color={selected ? ACTIVE : INACTIVE}
              />
              {badges?.[tab.key] ? (
                <View
                  style={{
                    position: "absolute",
                    top: -2,
                    right: -4,
                    width: 9,
                    height: 9,
                    borderRadius: 5,
                    backgroundColor: "#D9534F",
                    borderWidth: 1.5,
                    borderColor: "#FFFCF7",
                  }}
                />
              ) : null}
            </View>
            <Text
              style={{
                fontSize: 11,
                color: selected ? ACTIVE : INACTIVE,
                fontWeight: selected ? "700" : "400",
                textAlign: "center",
              }}
            >
              {tab.label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}
