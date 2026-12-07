import { useState } from "react";
import { Pressable, Switch, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { Button, Copy, Field } from "../../components/ui";
import { api, type Account, type Gender } from "../../services/api";
import GenderSelector from "./GenderSelector";

/** 내 정보 탭: 감정 리포트 바로가기, 닉네임·이메일·성별 변경, 상담 알림 설정, 비밀번호 변경 */
export default function MyInfo({
  account,
  onSaved,
  onOpenReport,
}: {
  account: Account;
  onSaved: (account: Account) => void;
  onOpenReport: () => void;
}) {
  const [nickname, setNickname] = useState(account.nickname);
  const [email, setEmail] = useState(account.email ?? "");
  const [gender, setGender] = useState<Gender>(account.gender);
  const [profileBusy, setProfileBusy] = useState(false);
  const [profileMessage, setProfileMessage] = useState("");

  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [passwordBusy, setPasswordBusy] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState("");
  const [alertBusy, setAlertBusy] = useState(false);
  const [alertMessage, setAlertMessage] = useState("");
  const alertOn = !!account.consents?.counseling_alert;

  async function toggleAlert(value: boolean) {
    setAlertBusy(true);
    setAlertMessage("");
    try {
      onSaved(
        await api<Account>("/me/consents", "POST", {
          consents: { counseling_alert: value },
        }),
      );
    } catch (e) {
      setAlertMessage(e instanceof Error ? e.message : "바꾸지 못했어요.");
    } finally {
      setAlertBusy(false);
    }
  }

  const profileChanged =
    nickname.trim() !== account.nickname ||
    email.trim().toLowerCase() !== (account.email ?? "") ||
    gender !== account.gender;

  async function saveProfile() {
    const name = nickname.trim();
    if (!name) return setProfileMessage("닉네임을 입력해 주세요.");
    setProfileBusy(true);
    setProfileMessage("");
    try {
      const patch: Record<string, string> = { nickname: name, gender };
      if (email.trim()) patch.email = email.trim();
      const saved = await api<Account>("/me", "PATCH", patch);
      onSaved(saved);
      setNickname(saved.nickname);
      setEmail(saved.email ?? "");
      setProfileMessage("저장했어요.");
    } catch (e) {
      setProfileMessage(
        e instanceof Error
          ? e.message
          : "저장하지 못했어요. 다시 시도해 주세요.",
      );
    } finally {
      setProfileBusy(false);
    }
  }

  async function changePassword() {
    if (next.length < 10)
      return setPasswordMessage("새 비밀번호는 10자 이상으로 정해 주세요.");
    if (next !== confirm)
      return setPasswordMessage(
        "새 비밀번호가 서로 달라요. 다시 확인해 주세요.",
      );
    setPasswordBusy(true);
    setPasswordMessage("");
    try {
      await api("/me/password", "POST", {
        current_password: current,
        new_password: next,
      });
      setCurrent("");
      setNext("");
      setConfirm("");
      setPasswordMessage(
        "비밀번호를 바꿨어요. 다른 기기에서는 다시 로그인해야 해요.",
      );
    } catch (e) {
      setPasswordMessage(
        e instanceof Error ? e.message : "바꾸지 못했어요. 다시 시도해 주세요.",
      );
    } finally {
      setPasswordBusy(false);
    }
  }

  return (
    <View style={{ gap: 16 }}>
      <Text
        accessibilityRole="header"
        style={{ fontSize: 22, fontWeight: "700", color: "#263D2D" }}
      >
        내 정보
      </Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="내 감정 리포트 보기"
        onPress={onOpenReport}
        style={{
          flexDirection: "row",
          alignItems: "center",
          gap: 12,
          padding: 16,
          borderRadius: 20,
          backgroundColor: "#E7EEE2",
        }}
      >
        <Ionicons name="calendar-outline" size={26} color="#526E46" />
        <View style={{ flex: 1 }}>
          <Text style={{ fontSize: 16, fontWeight: "700", color: "#263D2D" }}>
            내 감정 리포트
          </Text>
          <Text style={{ fontSize: 13, color: "#687168" }}>
            감정 달력과 육각형으로 매일·매달 마음을 돌아봐요
          </Text>
        </View>
        <Ionicons name="chevron-forward" size={20} color="#687168" />
      </Pressable>
      <Text style={{ fontSize: 17, fontWeight: "700", color: "#263D2D" }}>
        회원정보
      </Text>
      {account.username ? (
        <View style={{ gap: 4 }}>
          <Copy muted>아이디</Copy>
          <Text style={{ fontSize: 16, color: "#222922" }}>
            {account.username}
          </Text>
        </View>
      ) : null}
      <Field
        label="닉네임"
        value={nickname}
        onChangeText={setNickname}
        maxLength={40}
        editable={!profileBusy}
        autoCapitalize="none"
      />
      <Field
        label="이메일 (아이디·비밀번호 찾기에 써요)"
        value={email}
        onChangeText={setEmail}
        maxLength={254}
        editable={!profileBusy}
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType="email-address"
        placeholder="example@email.com"
      />
      {!account.email ? (
        <Copy muted>
          이메일을 등록해 두면 아이디나 비밀번호를 잊었을 때 찾을 수 있어요.
        </Copy>
      ) : null}
      <GenderSelector
        value={gender}
        onChange={setGender}
        disabled={profileBusy}
      />
      <Copy muted>성별은 그림 속 인물을 그릴 때 참고해요.</Copy>
      <Button
        label={profileBusy ? "저장 중…" : "저장하기"}
        disabled={profileBusy || !profileChanged}
        onPress={() => void saveProfile()}
      />
      {profileMessage ? <Copy>{profileMessage}</Copy> : null}

      <View
        style={{ height: 1, backgroundColor: "#E4E1D8", marginVertical: 8 }}
      />
      <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={{ fontSize: 16, fontWeight: "700", color: "#263D2D" }}>
            상담 추천 알림 (선택)
          </Text>
          <Copy muted>
            힘든 마음이 이어질 때 전문 상담사와의 대화를 권해 드려요. 나에게만
            보이고 상담사에게 자동으로 전달되지 않아요.
          </Copy>
        </View>
        <Switch
          accessibilityLabel="상담 추천 알림 받기"
          value={alertOn}
          disabled={alertBusy}
          onValueChange={(value) => void toggleAlert(value)}
          trackColor={{ false: "#CBCBC4", true: "#89A17C" }}
          thumbColor="#FFFCF7"
        />
      </View>
      {alertMessage ? <Copy>{alertMessage}</Copy> : null}

      <View
        style={{ height: 1, backgroundColor: "#E4E1D8", marginVertical: 8 }}
      />
      <Text style={{ fontSize: 17, fontWeight: "700", color: "#263D2D" }}>
        비밀번호 변경
      </Text>
      <Field
        label="현재 비밀번호"
        value={current}
        onChangeText={setCurrent}
        secureTextEntry
        autoCapitalize="none"
        editable={!passwordBusy}
      />
      <Field
        label="새 비밀번호 (10자 이상)"
        value={next}
        onChangeText={setNext}
        secureTextEntry
        autoCapitalize="none"
        editable={!passwordBusy}
      />
      <Field
        label="새 비밀번호 확인"
        value={confirm}
        onChangeText={setConfirm}
        secureTextEntry
        autoCapitalize="none"
        editable={!passwordBusy}
      />
      <Button
        label={passwordBusy ? "바꾸는 중…" : "비밀번호 바꾸기"}
        secondary
        disabled={passwordBusy || !current || !next || !confirm}
        onPress={() => void changePassword()}
      />
      {passwordMessage ? <Copy>{passwordMessage}</Copy> : null}
    </View>
  );
}
