import { Text } from "react-native";
import { styles } from "../../components/ui";
import { safetyNoticeParts } from "../../services/safetyNoticeDisplay";

export default function ChatReply({
  text,
  streaming = false,
}: {
  text: string;
  streaming?: boolean;
}) {
  return (
    <Text style={styles.copy}>
      {safetyNoticeParts(text, streaming).map((part, index) => (
        <Text key={index} style={part.bold ? { fontWeight: "700" } : undefined}>
          {part.text}
        </Text>
      ))}
    </Text>
  );
}
