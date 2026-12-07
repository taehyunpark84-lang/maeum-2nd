import { useEffect, useState } from "react";
import {
  ImageBackground,
  Keyboard,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  Text,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { SafeAreaView } from "react-native-safe-area-context";
import { Button, Copy, Field, styles } from "../../components/ui";
import { chatBackgrounds } from "../../config/chatBackgrounds";
import { api, saveToken, type Gender } from "../../services/api";
import ConsentChecklist from "../../components/ConsentChecklist";
import { emptyConsents, requiredAgreed } from "../../config/consents";
import GenderSelector from "./GenderSelector";
import FindAccount from "./FindAccount";

const USERNAME_RE = /^[a-zA-Z0-9_]{4,40}$/;
const EMAIL_RE = /^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$/;

/** 키보드가 떠 있는지. 떠 있을 때는 아래쪽 홈 바 여백을 빼서 입력 창과 키보드 사이 빈틈을 없앱니다. */
function useKeyboardVisible() {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const show = Keyboard.addListener(
      Platform.OS === "ios" ? "keyboardWillShow" : "keyboardDidShow",
      () => setVisible(true),
    );
    const hide = Keyboard.addListener(
      Platform.OS === "ios" ? "keyboardWillHide" : "keyboardDidHide",
      () => setVisible(false),
    );
    return () => {
      show.remove();
      hide.remove();
    };
  }, []);
  return visible;
}

export default function AuthScreen({
  onLogin,
  logoFont,
}: {
  onLogin: () => Promise<void>;
  logoFont?: string;
}) {
  const [register, setRegister] = useState(false);
  const [finding, setFinding] = useState<"id" | "password" | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [nickname, setNickname] = useState("");
  const [email, setEmail] = useState("");
  const [gender, setGender] = useState<Gender>("male");
  const [consents, setConsents] = useState(emptyConsents);
  // 중복 확인을 통과한 아이디(입력을 바꾸면 다시 확인해야 함)
  const [checkedName, setCheckedName] = useState("");
  const [checkMessage, setCheckMessage] = useState("");
  const [checking, setChecking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const keyboardVisible = useKeyboardVisible();

  const name = username.trim();
  const nameChecked = checkedName !== "" && checkedName === name.toLowerCase();
  const passwordMismatch = password2.length > 0 && password !== password2;
  const emailInvalid = email.trim().length > 0 && !EMAIL_RE.test(email.trim());

  const canSubmit = register
    ? !busy &&
      nameChecked &&
      password.length >= 10 &&
      password === password2 &&
      nickname.trim().length > 0 &&
      EMAIL_RE.test(email.trim()) &&
      requiredAgreed(consents)
    : !busy && name.length >= 4 && password.length >= 10;

  async function checkUsername() {
    if (!USERNAME_RE.test(name)) {
      setCheckedName("");
      setCheckMessage("영문·숫자·밑줄(_) 4~40자로 정해 주세요.");
      return;
    }
    setChecking(true);
    setCheckMessage("");
    try {
      const result = await api<{ available: boolean; message: string }>(
        `/auth/check-username?username=${encodeURIComponent(name)}`,
      );
      setCheckedName(result.available ? name.toLowerCase() : "");
      setCheckMessage(result.message);
    } catch (e) {
      setCheckMessage(e instanceof Error ? e.message : "확인하지 못했어요.");
    } finally {
      setChecking(false);
    }
  }

  async function submit() {
    if (!canSubmit) return;
    setBusy(true);
    setError("");
    try {
      const body = { username: name, password };
      if (register)
        await api("/auth/register", "POST", {
          ...body,
          nickname: nickname.trim(),
          email: email.trim(),
          gender,
          consents,
        });
      const result = await api<{ token: string }>("/auth/login", "POST", body);
      await saveToken(result.token);
      setPassword("");
      setPassword2("");
      await onLogin();
    } catch (e) {
      setError(e instanceof Error ? e.message : "로그인에 실패했습니다.");
    } finally {
      setBusy(false);
    }
  }

  function switchMode() {
    setRegister(!register);
    setError("");
    setPassword("");
    setPassword2("");
    setCheckMessage("");
  }

  return (
    <ImageBackground source={chatBackgrounds.forest} style={styles.screen}>
      <KeyboardAvoidingView
        style={{
          flex: 1,
          justifyContent: "flex-end",
          // 회원가입은 화면 전체를 쓰므로, 키보드가 올라와도 뒤 배경 사진이 비치지 않게 같은 색으로 채웁니다.
          backgroundColor: register ? "#FFFCF7" : "transparent",
        }}
        behavior={Platform.OS === "ios" ? "padding" : "height"}
      >
        <SafeAreaView
          edges={
            register
              ? keyboardVisible
                ? ["top"]
                : ["top", "bottom"]
              : keyboardVisible
                ? []
                : ["bottom"]
          }
          style={{
            // 회원가입은 항목이 많아 화면을 거의 다 쓰게 펼칩니다.
            maxHeight: register ? "100%" : "90%",
            flex: register ? 1 : undefined,
            backgroundColor: "#FFFCF7F5",
            borderTopLeftRadius: register ? 0 : 32,
            borderTopRightRadius: register ? 0 : 32,
          }}
        >
          <ScrollView
            keyboardShouldPersistTaps="handled"
            keyboardDismissMode="interactive"
            contentContainerStyle={[styles.content, { paddingBottom: 40 }]}
          >
            <View style={{ alignItems: "center" }}>
              <Ionicons name="leaf-outline" size={20} color="#526E45" />
              <Text
                accessibilityRole="header"
                style={{
                  fontFamily: logoFont,
                  fontSize: 24,
                  lineHeight: 34,
                  color: "#263D2D",
                  textAlign: "center",
                }}
              >
                {register ? "회원가입" : "마음이 머무는 곳"}
              </Text>
            </View>
            {!register && <Copy>당신의 이야기가 작품으로 머무는 공간</Copy>}

            {/* 아이디 (+ 중복 확인) */}
            {register ? (
              <View style={{ gap: 6 }}>
                <View
                  style={{
                    flexDirection: "row",
                    alignItems: "flex-end",
                    gap: 8,
                  }}
                >
                  <View style={{ flex: 1 }}>
                    <Field
                      label="아이디 · 영문/숫자/밑줄 4~40자"
                      value={username}
                      onChangeText={(value) => {
                        setUsername(value);
                        setCheckMessage("");
                      }}
                      autoCapitalize="none"
                      autoCorrect={false}
                      maxLength={40}
                      editable={!busy}
                    />
                  </View>
                  <Pressable
                    accessibilityRole="button"
                    accessibilityLabel="아이디 중복 확인"
                    disabled={checking || busy || name.length === 0}
                    onPress={() => void checkUsername()}
                    style={{
                      minHeight: 52,
                      paddingHorizontal: 14,
                      borderRadius: 16,
                      justifyContent: "center",
                      backgroundColor: nameChecked ? "#E7EEE2" : "#526E46",
                      opacity: checking || name.length === 0 ? 0.5 : 1,
                    }}
                  >
                    <Text
                      style={{
                        color: nameChecked ? "#526E46" : "white",
                        fontWeight: "700",
                      }}
                    >
                      {checking
                        ? "확인 중"
                        : nameChecked
                          ? "확인됨 ✓"
                          : "중복 확인"}
                    </Text>
                  </Pressable>
                </View>
                {checkMessage ? (
                  <Text
                    style={{
                      fontSize: 13,
                      color: nameChecked ? "#526E46" : "#B4483F",
                    }}
                  >
                    {checkMessage}
                  </Text>
                ) : name && !nameChecked ? (
                  <Text style={{ fontSize: 13, color: "#8A918A" }}>
                    아이디 중복 확인을 눌러 주세요.
                  </Text>
                ) : null}
              </View>
            ) : (
              <Field
                label="아이디"
                value={username}
                onChangeText={setUsername}
                autoCapitalize="none"
                autoCorrect={false}
                maxLength={40}
                editable={!busy}
              />
            )}

            <Field
              label={register ? "비밀번호 · 10자 이상" : "비밀번호"}
              value={password}
              onChangeText={setPassword}
              secureTextEntry
              maxLength={128}
              editable={!busy}
              autoCapitalize="none"
            />

            {register && (
              <>
                <View style={{ gap: 6 }}>
                  <Field
                    label="비밀번호 확인"
                    value={password2}
                    onChangeText={setPassword2}
                    secureTextEntry
                    maxLength={128}
                    editable={!busy}
                    autoCapitalize="none"
                  />
                  {password2.length > 0 ? (
                    <Text
                      style={{
                        fontSize: 13,
                        color: passwordMismatch ? "#B4483F" : "#526E46",
                      }}
                    >
                      {passwordMismatch
                        ? "비밀번호가 서로 달라요."
                        : password.length < 10
                          ? "비밀번호는 10자 이상이어야 해요."
                          : "비밀번호가 일치해요."}
                    </Text>
                  ) : null}
                </View>
                <Field
                  label="닉네임"
                  value={nickname}
                  onChangeText={setNickname}
                  maxLength={40}
                  editable={!busy}
                />
                <View style={{ gap: 6 }}>
                  <Field
                    label="이메일 · 아이디/비밀번호 찾기에 사용"
                    value={email}
                    onChangeText={setEmail}
                    maxLength={254}
                    editable={!busy}
                    autoCapitalize="none"
                    autoCorrect={false}
                    keyboardType="email-address"
                    placeholder="example@email.com"
                  />
                  {emailInvalid ? (
                    <Text style={{ fontSize: 13, color: "#B4483F" }}>
                      이메일 형식을 확인해 주세요.
                    </Text>
                  ) : null}
                </View>
                <GenderSelector
                  value={gender}
                  onChange={setGender}
                  disabled={busy}
                />
                <ConsentChecklist
                  value={consents}
                  onChange={setConsents}
                  disabled={busy}
                />
              </>
            )}

            {error ? <Copy>{error}</Copy> : null}
            <Button
              label={
                busy ? "연결 중…" : register ? "가입하고 시작하기" : "로그인"
              }
              disabled={!canSubmit}
              onPress={() => void submit()}
            />
            {!register && (
              <View
                style={{
                  flexDirection: "row",
                  justifyContent: "center",
                  alignItems: "center",
                  gap: 6,
                }}
              >
                <Pressable
                  accessibilityRole="button"
                  onPress={() => setFinding("id")}
                  style={{
                    minHeight: 44,
                    justifyContent: "center",
                    paddingHorizontal: 8,
                  }}
                >
                  <Text style={{ color: "#526E46", fontSize: 14 }}>
                    아이디 찾기
                  </Text>
                </Pressable>
                <Text style={{ color: "#C9C5BB" }}>|</Text>
                <Pressable
                  accessibilityRole="button"
                  onPress={() => setFinding("password")}
                  style={{
                    minHeight: 44,
                    justifyContent: "center",
                    paddingHorizontal: 8,
                  }}
                >
                  <Text style={{ color: "#526E46", fontSize: 14 }}>
                    비밀번호 찾기
                  </Text>
                </Pressable>
              </View>
            )}
            <Button
              secondary
              label={register ? "이미 계정이 있어요" : "처음이신가요? 회원가입"}
              disabled={busy}
              onPress={switchMode}
            />
          </ScrollView>
        </SafeAreaView>
      </KeyboardAvoidingView>
      {finding && (
        <FindAccount
          mode={finding}
          onModeChange={setFinding}
          onClose={() => setFinding(null)}
          onFoundUsername={(value) => setUsername(value)}
        />
      )}
    </ImageBackground>
  );
}
