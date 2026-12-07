import { useState } from "react";
import { Modal, ScrollView, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { Button, Copy } from "../../components/ui";
import ConsentChecklist from "../../components/ConsentChecklist";
import {
  emptyConsents,
  requiredAgreed,
  type ConsentState,
} from "../../config/consents";
import { api, type Account } from "../../services/api";

/**
 * 동의 기록이 없는 기존 회원(또는 동의 문구가 바뀐 뒤 처음 로그인한 회원)에게 보이는 동의 화면.
 * 필수 항목에 동의하기 전에는 닫을 수 없고, 원하지 않으면 로그아웃할 수 있어요.
 */
export default function ConsentGate({
  account,
  onAgreed,
  onLogout,
}: {
  account: Account;
  onAgreed: (account: Account) => void;
  onLogout: () => void;
}) {
  const [value, setValue] = useState<ConsentState>(() => ({
    ...emptyConsents(),
    counseling_alert: !!account.consents?.counseling_alert,
  }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit() {
    setBusy(true);
    setError("");
    try {
      onAgreed(await api<Account>("/me/consents", "POST", { consents: value }));
    } catch (e) {
      setError(e instanceof Error ? e.message : "저장하지 못했어요.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal animationType="fade" onRequestClose={() => {}}>
      <SafeAreaView style={{ flex: 1, backgroundColor: "#F7F4ED" }}>
        <ScrollView contentContainerStyle={{ padding: 24, gap: 16 }}>
          <Text
            accessibilityRole="header"
            style={{ fontSize: 22, fontWeight: "700", color: "#263D2D" }}
          >
            서비스 이용 동의
          </Text>
          <Copy>
            {account.nickname}님, 대화 속 감정을 기록하고 리포트로 보여 드리려면
            아래 항목에 동의가 필요해요. 각 항목의 &apos;보기&apos;를 눌러
            내용을 확인할 수 있어요.
          </Copy>
          <ConsentChecklist value={value} onChange={setValue} disabled={busy} />
          {error ? <Copy>{error}</Copy> : null}
          <Button
            label={busy ? "저장 중…" : "동의하고 계속하기"}
            disabled={busy || !requiredAgreed(value)}
            onPress={() => void submit()}
          />
          <View style={{ alignItems: "center" }}>
            <Button
              label="동의하지 않고 로그아웃"
              secondary
              disabled={busy}
              onPress={onLogout}
            />
          </View>
        </ScrollView>
      </SafeAreaView>
    </Modal>
  );
}
