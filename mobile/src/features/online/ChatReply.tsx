import { Text } from "react-native";
import { styles } from "../../components/ui";
import { safetyNoticeParts } from "../../services/safetyNoticeDisplay";

export default function ChatReply({
  text,
  streaming = false,
  debugText,
}: {
  text: string;
  streaming?: boolean;
  debugText?: string;
}) {
  return (
    <>
      {debugText ? (
        <Text
          accessibilityLabel={`KoELECTRA 감정 디버깅: ${debugText}`}
          style={{
            fontSize: 12,
            lineHeight: 18,
            color: "#526345",
            marginBottom: 8,
          }}
        >
          {debugText}
        </Text>
      ) : null}
      <Text style={styles.copy}>
        {safetyNoticeParts(text, streaming).map((part, index) => (
          <Text
            key={index}
            style={part.bold ? { fontWeight: "700" } : undefined}
          >
            {part.text}
          </Text>
        ))}
      </Text>
    </>
  );
}
