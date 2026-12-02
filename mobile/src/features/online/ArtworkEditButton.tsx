import { Pressable, Text } from "react-native";
import { Ionicons } from "@expo/vector-icons";

export default function ArtworkEditButton({
  onPress,
  disabled = false,
}: {
  onPress: () => void;
  disabled?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="작품 수정"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => ({
        minHeight: 44,
        flexDirection: "row",
        alignItems: "center",
        gap: 4,
        opacity: disabled ? 0.45 : pressed ? 0.65 : 1,
      })}
    >
      <Ionicons name="create-outline" size={14} color="#526E45" />
      <Text style={{ fontSize: 12, color: "#526E45" }}>작품 수정</Text>
    </Pressable>
  );
}
