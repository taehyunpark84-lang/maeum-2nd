import { STORAGE_PREFIX } from "../../config/environment";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppState, Modal, Pressable, Text, View } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Ionicons } from "@expo/vector-icons";
import { api } from "../../services/api";

/**
 * 상담 추천 알림.
 * 서버(/wellbeing/counseling-suggestion)가 기준(14일 연속 또는 30일 내 14번)을 판단하고,
 * 앱은 팝업과 상담 탭 빨간 점을 보여 줍니다. 팝업을 닫으면 SNOOZE_DAYS 뒤에 다시 띄웁니다.
 */
const SNOOZE_DAYS = 3;
const KEY = `${STORAGE_PREFIX}.counselingSnoozeUntil:`;

export type CounselingSuggestionResult = {
  suggest: boolean;
  reason: "streak" | "count" | null;
  streak_days: number;
  count: number;
  window_days: number;
};

export function useCounselingSuggestion(accountId: string | null) {
  const [snapshot, setSnapshot] = useState<{
    accountId: string; result: CounselingSuggestionResult; popup: boolean;
  } | null>(null);
  const lifecycle = useRef({ active: false });
  const result = snapshot?.accountId === accountId ? snapshot.result : null;
  const popup = snapshot?.accountId === accountId && snapshot.popup;
  const check = useCallback(async () => {
    if (!accountId) return;
    const token = lifecycle.current;
    try {
      const value = await api<CounselingSuggestionResult>("/wellbeing/counseling-suggestion");
      const until = Number((await AsyncStorage.getItem(KEY + accountId)) || 0);
      if (token.active) {
        setSnapshot({ accountId, result: value, popup: value.suggest && Date.now() >= until });
      }
    } catch {
      // 알림 확인이 실패해도 앱 사용은 막지 않습니다.
    }
  }, [accountId]);
  useEffect(() => {
    const token = { active: true };
    lifecycle.current = token;
    const timer = setTimeout(() => { if (accountId) void check(); }, 0);
    const sub = AppState.addEventListener("change", (state) => {
      if (state === "active") void check();
    });
    return () => { token.active = false; clearTimeout(timer); sub.remove(); };
  }, [accountId, check]);
  const snooze = useCallback(() => {
    setSnapshot((current) => current?.accountId === accountId ? { ...current, popup: false } : current);
    if (accountId) AsyncStorage.setItem(KEY + accountId, String(Date.now() + SNOOZE_DAYS * 86400 * 1000)).catch(() => {});
  }, [accountId]);
  return { badge: !!result?.suggest, popup, result, snooze, check };
}

export function CounselingSuggestionPopup({
  visible,
  result,
  onOpenCounseling,
  onLater,
}: {
  visible: boolean;
  result: CounselingSuggestionResult | null;
  onOpenCounseling: () => void;
  onLater: () => void;
}) {
  if (!visible || !result) return null;
  const detail =
    result.reason === "streak"
      ? `최근 ${result.streak_days}일 동안 매일 마음이 무거운 이야기가 이어졌어요.`
      : `최근 ${result.window_days}일 동안 마음이 무거운 순간이 ${result.count}번 있었어요.`;
  return (
    <Modal transparent animationType="fade" onRequestClose={onLater}>
      <View
        style={{
          flex: 1,
          backgroundColor: "#00000066",
          justifyContent: "center",
          padding: 28,
        }}
      >
        <View
          accessibilityRole="alert"
          style={{
            backgroundColor: "#FFFCF7",
            borderRadius: 24,
            padding: 24,
            gap: 14,
          }}
        >
          <View style={{ alignItems: "center" }}>
            <View
              style={{
                width: 56,
                height: 56,
                borderRadius: 28,
                backgroundColor: "#E7EEE2",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Ionicons name="people-outline" size={28} color="#526E46" />
            </View>
          </View>
          <Text
            style={{
              fontSize: 19,
              fontWeight: "700",
              color: "#263D2D",
              textAlign: "center",
            }}
          >
            요즘 마음이 많이 무거웠죠
          </Text>
          <Text
            style={{
              fontSize: 15,
              lineHeight: 23,
              color: "#3B463B",
              textAlign: "center",
            }}
          >
            {detail}
            {"\n"}혼자 견디지 않아도 괜찮아요. 전문 상담사와 이야기를 나눠 보는
            건 어떨까요?
          </Text>
          <Pressable
            accessibilityRole="button"
            onPress={onOpenCounseling}
            style={{
              backgroundColor: "#526E46",
              borderRadius: 26,
              minHeight: 50,
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <Text style={{ color: "white", fontSize: 16, fontWeight: "700" }}>
              상담사와 이야기해 보기
            </Text>
          </Pressable>
          <Pressable
            accessibilityRole="button"
            onPress={onLater}
            style={{
              minHeight: 44,
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <Text style={{ color: "#687168", fontSize: 15 }}>
              나중에 할게요
            </Text>
          </Pressable>
          <Text
            style={{
              fontSize: 12,
              lineHeight: 18,
              color: "#8A918A",
              textAlign: "center",
            }}
          >
            지금 많이 힘들다면 언제든 109(자살예방상담전화)에 전화할 수 있어요.
          </Text>
        </View>
      </View>
    </Modal>
  );
}
