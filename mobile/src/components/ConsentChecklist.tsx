import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import {
  CONSENT_ITEMS,
  type ConsentItem,
  type ConsentState,
} from "../config/consents";

const GREEN = "#526E46";

function Check({ on }: { on: boolean }) {
  return (
    <Ionicons
      name={on ? "checkmark-circle" : "ellipse-outline"}
      size={24}
      color={on ? GREEN : "#9AA19A"}
    />
  );
}

/** 회원가입·재동의 화면에서 같이 쓰는 동의 체크리스트 */
export default function ConsentChecklist({
  value,
  onChange,
  disabled = false,
}: {
  value: ConsentState;
  onChange: (next: ConsentState) => void;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState<ConsentItem | null>(null);
  const all = CONSENT_ITEMS.every((item) => value[item.key]);
  const toggleAll = () => {
    const next = { ...value };
    CONSENT_ITEMS.forEach((item) => (next[item.key] = !all));
    onChange(next);
  };
  return (
    <View
      style={{
        borderWidth: 1,
        borderColor: "#DAD6CB",
        borderRadius: 18,
        padding: 14,
        gap: 4,
        backgroundColor: "#FFFCF7",
      }}
    >
      <Pressable
        accessibilityRole="checkbox"
        accessibilityState={{ checked: all, disabled }}
        disabled={disabled}
        onPress={toggleAll}
        style={{
          flexDirection: "row",
          alignItems: "center",
          gap: 10,
          minHeight: 44,
          borderBottomWidth: 1,
          borderColor: "#E4E1D8",
          paddingBottom: 8,
          marginBottom: 4,
        }}
      >
        <Check on={all} />
        <Text style={{ fontSize: 16, fontWeight: "700", color: "#222922" }}>
          전체 동의 (선택 항목 포함)
        </Text>
      </Pressable>
      {CONSENT_ITEMS.map((item) => (
        <View key={item.key}>
          <View style={{ flexDirection: "row", alignItems: "center" }}>
            <Pressable
              accessibilityRole="checkbox"
              accessibilityLabel={`${item.required ? "필수" : "선택"} ${item.title}`}
              accessibilityState={{ checked: value[item.key], disabled }}
              disabled={disabled}
              onPress={() =>
                onChange({ ...value, [item.key]: !value[item.key] })
              }
              style={{
                flex: 1,
                flexDirection: "row",
                alignItems: "center",
                gap: 10,
                minHeight: 44,
              }}
            >
              <Check on={value[item.key]} />
              <Text style={{ flex: 1, fontSize: 14, color: "#222922" }}>
                <Text
                  style={{
                    color: item.required ? "#B4483F" : "#687168",
                    fontWeight: "700",
                  }}
                >
                  {item.required ? "[필수] " : "[선택] "}
                </Text>
                {item.title.replace("(선택) ", "")}
              </Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${item.title} 내용 ${open === item.key ? "접기" : "보기"}`}
              onPress={() => setOpen(open === item.key ? null : item.key)}
              style={{
                minHeight: 44,
                justifyContent: "center",
                paddingLeft: 8,
              }}
            >
              <Text style={{ color: GREEN, fontSize: 13 }}>
                {open === item.key ? "접기" : "보기"}
              </Text>
            </Pressable>
          </View>
          {open === item.key && (
            <Text
              style={{
                fontSize: 13,
                lineHeight: 20,
                color: "#555E55",
                backgroundColor: "#F3F1EA",
                borderRadius: 12,
                padding: 12,
                marginBottom: 6,
              }}
            >
              {item.body}
            </Text>
          )}
        </View>
      ))}
    </View>
  );
}
