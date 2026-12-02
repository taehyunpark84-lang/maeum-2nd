import { useRef, useState } from "react";
import { Button, Copy } from "../../components/ui";

export default function DiscussionLogout({
  onLogout,
  onPause,
}: {
  onLogout: () => Promise<void>;
  onPause: () => void;
}) {
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function logout() {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    onPause();
    try {
      await onLogout();
    } catch (e) {
      setError(e instanceof Error ? e.message : "로그아웃하지 못했어요.");
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  return (
    <>
      <Button
        label={busy ? "로그아웃 중…" : "로그아웃"}
        secondary
        disabled={busy}
        onPress={() => void logout()}
      />
      {error ? <Copy>{error}</Copy> : null}
    </>
  );
}
