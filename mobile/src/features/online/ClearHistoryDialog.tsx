import { useState } from "react";
import { Modal, Pressable, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";

/**
 * 대화 전체 삭제 확인 창.
 * 감정 리포트 기록은 기본으로 남기고, 사용자가 체크하면 함께 지웁니다.
 */
export default function ClearHistoryDialog({
  onCancel,
  onConfirm,
}: {
  onCancel: () => void;
  onConfirm: (clearEmotions: boolean) => void;
}) {
  const [clearEmotions, setClearEmotions] = useState(false);
  return (
    <Modal transparent animationType="fade" onRequestClose={onCancel}>
      <View
        style={{
          flex: 1,
          backgroundColor: "#00000066",
          justifyContent: "center",
          padding: 28,
        }}
      >
        <View
          accessibilityRole="alert"
          style={{
            backgroundColor: "#FFFCF7",
            borderRadius: 24,
            padding: 22,
            gap: 14,
          }}
        >
          <Text style={{ fontSize: 18, fontWeight: "700", color: "#263D2D" }}>
            모든 공간 대화를 삭제할까요?
          </Text>
          <Text style={{ fontSize: 14, lineHeight: 21, color: "#3B463B" }}>
            모든 공간의 대화와 AI 기억을 삭제하고 새 대화를 시작합니다. 이전
            내용은 이후 대화·그림 생성에 참고하지 않습니다. 갤러리 작품과
            감정회의는 유지됩니다. 되돌릴 수 없습니다.
          </Text>
          <Pressable
            accessibilityRole="checkbox"
            accessibilityState={{ checked: clearEmotions }}
            accessibilityLabel="감정 리포트 기록도 함께 지우기"
            onPress={() => setClearEmotions(!clearEmotions)}
            style={{
              flexDirection: "row",
              gap: 10,
              padding: 12,
              borderRadius: 14,
              backgroundColor: "#F3F1EA",
            }}
          >
            <Ionicons
              name={clearEmotions ? "checkbox" : "square-outline"}
              size={22}
              color={clearEmotions ? "#526E46" : "#8A918A"}
            />
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={{ fontSize: 15, color: "#222922" }}>
                감정 리포트 기록도 함께 지우기
              </Text>
              <Text style={{ fontSize: 13, color: "#687168" }}>
                (체크하지 않으면 감정 리포트는 그대로 남아요)
              </Text>
            </View>
          </Pressable>
          <View style={{ flexDirection: "row", gap: 10 }}>
            <Pressable
              accessibilityRole="button"
              onPress={onCancel}
              style={{
                flex: 1,
                minHeight: 48,
                borderRadius: 24,
                alignItems: "center",
                justifyContent: "center",
                backgroundColor: "#EEEDE5",
              }}
            >
              <Text style={{ fontSize: 16, color: "#222922" }}>취소</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              onPress={() => onConfirm(clearEmotions)}
              style={{
                flex: 1,
                minHeight: 48,
                borderRadius: 24,
                alignItems: "center",
                justifyContent: "center",
                backgroundColor: "#B4483F",
              }}
            >
              <Text style={{ fontSize: 16, color: "white", fontWeight: "700" }}>
                전체 삭제
              </Text>
            </Pressable>
          </View>
        </View>
      </View>
    </Modal>
  );
}
