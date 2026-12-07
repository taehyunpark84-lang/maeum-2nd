import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { Button, Copy, Field, Sheet } from "../../components/ui";
import { api } from "../../services/api";

const EMAIL_RE = /^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$/;

/**
 * 아이디 찾기 / 비밀번호 찾기.
 * - 아이디 찾기: 가입한 이메일로 아이디를 보내 줘요.
 * - 비밀번호 찾기: 아이디+이메일 → 메일로 받은 6자리 인증번호 → 새 비밀번호.
 */
export default function FindAccount({
  mode,
  onModeChange,
  onClose,
  onFoundUsername,
}: {
  mode: "id" | "password";
  onModeChange: (mode: "id" | "password") => void;
  onClose: () => void;
  onFoundUsername: (username: string) => void;
}) {
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [code, setCode] = useState("");
  const [next, setNext] = useState("");
  const [next2, setNext2] = useState("");
  const [step, setStep] = useState<"form" | "code" | "done">("form");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const emailOk = EMAIL_RE.test(email.trim());

  function changeMode(value: "id" | "password") {
    setStep("form");
    setMessage("");
    setCode("");
    onModeChange(value);
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    try {
      await action();
    } catch (e) {
      setMessage(
        e instanceof Error ? e.message : "잠시 후 다시 시도해 주세요.",
      );
    } finally {
      setBusy(false);
    }
  }

  const findId = () =>
    run(async () => {
      await api("/auth/find-id", "POST", { email: email.trim() });
      setStep("done");
      setMessage(
        "입력한 이메일로 가입된 아이디가 있으면 메일로 보냈어요. 받은편지함(스팸함 포함)을 확인해 주세요.",
      );
    });

  const requestCode = () =>
    run(async () => {
      await api("/auth/password-reset/request", "POST", {
        username: username.trim(),
        email: email.trim(),
      });
      setStep("code");
      setMessage(
        "아이디와 이메일이 맞으면 6자리 인증번호를 메일로 보냈어요. 10분 안에 입력해 주세요.",
      );
    });

  const confirm = () =>
    run(async () => {
      if (next.length < 10)
        throw new Error("새 비밀번호는 10자 이상으로 정해 주세요.");
      if (next !== next2) throw new Error("새 비밀번호가 서로 달라요.");
      await api("/auth/password-reset/confirm", "POST", {
        username: username.trim(),
        code: code.trim(),
        new_password: next,
      });
      onFoundUsername(username.trim());
      setStep("done");
      setMessage("비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요.");
    });

  return (
    <Sheet
      title={mode === "id" ? "아이디 찾기" : "비밀번호 찾기"}
      onClose={onClose}
      avoidKeyboard
    >
      <View style={{ flexDirection: "row", gap: 8 }}>
        {(
          [
            ["id", "아이디 찾기"],
            ["password", "비밀번호 찾기"],
          ] as const
        ).map(([key, label]) => (
          <Pressable
            key={key}
            accessibilityRole="tab"
            accessibilityState={{ selected: mode === key }}
            onPress={() => changeMode(key)}
            style={{
              flex: 1,
              minHeight: 44,
              borderRadius: 22,
              alignItems: "center",
              justifyContent: "center",
              backgroundColor: mode === key ? "#526E46" : "#EEEDE5",
            }}
          >
            <Text
              style={{
                color: mode === key ? "white" : "#222922",
                fontWeight: "600",
              }}
            >
              {label}
            </Text>
          </Pressable>
        ))}
      </View>

      {mode === "id" ? (
        step === "done" ? null : (
          <>
            <Copy muted>가입할 때 입력한 이메일을 적어 주세요.</Copy>
            <Field
              label="이메일"
              value={email}
              onChangeText={setEmail}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="email-address"
              editable={!busy}
            />
            <Button
              label={busy ? "보내는 중…" : "아이디 메일로 받기"}
              disabled={busy || !emailOk}
              onPress={() => void findId()}
            />
          </>
        )
      ) : step === "form" ? (
        <>
          <Copy muted>아이디와 가입할 때 입력한 이메일을 적어 주세요.</Copy>
          <Field
            label="아이디"
            value={username}
            onChangeText={setUsername}
            autoCapitalize="none"
            autoCorrect={false}
            editable={!busy}
          />
          <Field
            label="이메일"
            value={email}
            onChangeText={setEmail}
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="email-address"
            editable={!busy}
          />
          <Button
            label={busy ? "보내는 중…" : "인증번호 받기"}
            disabled={busy || username.trim().length < 4 || !emailOk}
            onPress={() => void requestCode()}
          />
        </>
      ) : step === "code" ? (
        <>
          <Field
            label="인증번호 6자리"
            value={code}
            onChangeText={(v) => setCode(v.replace(/\D/g, "").slice(0, 6))}
            keyboardType="number-pad"
            maxLength={6}
            editable={!busy}
          />
          <Field
            label="새 비밀번호 (10자 이상)"
            value={next}
            onChangeText={setNext}
            secureTextEntry
            autoCapitalize="none"
            editable={!busy}
          />
          <Field
            label="새 비밀번호 확인"
            value={next2}
            onChangeText={setNext2}
            secureTextEntry
            autoCapitalize="none"
            editable={!busy}
          />
          <Button
            label={busy ? "바꾸는 중…" : "비밀번호 바꾸기"}
            disabled={busy || code.length !== 6 || !next || !next2}
            onPress={() => void confirm()}
          />
          <Button
            label="인증번호 다시 받기"
            secondary
            disabled={busy}
            onPress={() => void requestCode()}
          />
        </>
      ) : null}

      {message ? <Copy>{message}</Copy> : null}
      {step === "done" && <Button label="로그인하러 가기" onPress={onClose} />}
    </Sheet>
  );
}
