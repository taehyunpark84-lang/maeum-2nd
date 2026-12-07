import { useRef, useState } from "react";
import { Alert } from "react-native";
import { TextButton } from "./ui";

/**
 * 모든 탭 오른쪽 위에 들어가는 로그아웃 버튼(공용).
 * 실수로 누르는 걸 막기 위해 한 번 확인한 뒤 로그아웃합니다.
 */
export default function LogoutButton({
  onLogout,
  onBeforeLogout,
  disabled = false,
}: {
  onLogout: () => Promise<void> | void;
  /** 로그아웃 직전에 할 일(예: 감정회의 일시정지) */
  onBeforeLogout?: () => void;
  disabled?: boolean;
}) {
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);

  async function run() {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    onBeforeLogout?.();
    try {
      await onLogout();
    } catch (e) {
      Alert.alert(
        "로그아웃하지 못했어요",
        e instanceof Error ? e.message : "잠시 후 다시 시도해 주세요.",
      );
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return (
    <TextButton
      label={busy ? "로그아웃 중" : "로그아웃"}
      disabled={disabled || busy}
      onPress={() =>
        Alert.alert("로그아웃", "로그아웃할까요?", [
          { text: "취소", style: "cancel" },
          {
            text: "로그아웃",
            style: "destructive",
            onPress: () => void run(),
          },
        ])
      }
    />
  );
}
