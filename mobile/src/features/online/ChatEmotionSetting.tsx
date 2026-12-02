import { Switch, View } from "react-native";
import { Button, Copy, styles } from "../../components/ui";
import type {
  AccountSettings,
  ProfileState,
} from "../../services/accountSettings";
import {
  recentEmotionText,
  type RecentEmotion,
} from "../../services/chatEmotion";
export default function ChatEmotionSetting({
  control,
  state,
  recent,
  mock = false,
}: {
  control?: AccountSettings;
  state?: ProfileState;
  recent?: RecentEmotion | null;
  mock?: boolean;
}) {
  const confirmed = state?.account?.chat_emotion_reference_enabled;
  const enabled = typeof confirmed === "boolean" && confirmed;
  const disabled = !control || state?.status !== "ready";
  const status = !control
    ? "서버 없는 시연 모드에서는 지원하지 않습니다"
    : state?.status === "unsupported"
      ? "서버 업데이트 필요 · 감정 참고 사용 불가"
      : state?.status === "loading"
        ? "불러오는 중 · 전송 대기"
        : state?.status === "saving"
          ? state.desired === undefined
            ? "설정 저장 중 · 전송 대기"
            : `${state.desired ? "ON" : "OFF"}으로 저장 중 · 전송 대기`
          : state?.status === "unknown"
            ? "저장 상태 확인 필요"
            : enabled
              ? "6감정 참고 방식 · 점수 기준 없이 적용"
              : "기존 방식 · 감정 분석 없이 대화";
  return (
    <View style={{ gap: 10 }}>
      <View style={[styles.row, { flexWrap: "wrap" }]}>
        <View style={{ flex: 1, minWidth: 180 }}>
          <Copy>채팅 감정 참고 (디버깅)</Copy>
        </View>
        <Switch
          accessibilityLabel="채팅 감정 참고 (디버깅)"
          accessibilityState={{ checked: enabled, disabled }}
          value={enabled}
          disabled={disabled}
          onValueChange={(value) =>
            void control?.save({ chat_emotion_reference_enabled: value })
          }
        />
      </View>
      <Copy muted>
        켜면 6감정 점수를 모두 참고합니다. GPT가 먼저 독립적으로 판단하고, 감정
        확인이 꼭 필요한 경우에만 물어봅니다.
      </Copy>
      <Copy>다음 요청 설정: {status}</Copy>
      {mock && control && <Copy muted>시연 모드 · 실제 감정 분석 미수행</Copy>}
      {state?.error ? <Copy>{state.error}</Copy> : null}
      {control && (state?.status === "unknown" || !!state?.error) && (
        <>
          <Button
            label="서버 값 재확인"
            secondary
            disabled={state.busy}
            onPress={() => void control.refresh()}
          />
          {control.canRetry() && (
            <Button
              label="요청한 설정 다시 저장"
              secondary
              disabled={state.busy}
              onPress={() => void control.retry()}
            />
          )}
        </>
      )}
      {control && <Copy muted>{recentEmotionText(recent ?? null)}</Copy>}
    </View>
  );
}
