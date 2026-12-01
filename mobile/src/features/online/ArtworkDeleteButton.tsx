import { Pressable, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";

export default function ArtworkDeleteButton({
  onPress,
  disabled = false,
}: {
  onPress: () => void;
  disabled?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="작품 삭제"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => ({
        alignSelf: "flex-start",
        minHeight: 44,
        justifyContent: "center",
        opacity: disabled ? 0.45 : pressed ? 0.65 : 1,
      })}
    >
      <View
        style={{
          flexDirection: "row",
          alignItems: "center",
          gap: 5,
          paddingHorizontal: 10,
          paddingVertical: 5,
          borderRadius: 12,
          backgroundColor: "#ECEDE5",
        }}
      >
        <Ionicons name="trash-outline" size={14} color="#70796B" />
        <Text
          style={{
            fontSize: 12,
            lineHeight: 18,
            fontWeight: "400",
            color: "#70796B",
          }}
        >
          작품 삭제
        </Text>
      </View>
    </Pressable>
  );
}
