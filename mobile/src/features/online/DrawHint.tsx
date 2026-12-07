import { STORAGE_PREFIX } from "../../config/environment";
import { useCallback, useEffect, useRef, useState } from "react";
import { Animated, Pressable, Text, View } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";

/**
 * 대화방 그림 버튼 안내 말풍선.
 * 방마다 처음 들어갔을 때 한 번만 보여 주고, 본 방은 기기에 기억해 둡니다.
 * (다시 보이게 테스트하려면 앱 데이터를 지우거나 KEY 접두사를 바꾸세요.)
 */
const KEY = `${STORAGE_PREFIX}.drawHintSeen:`;
const AUTO_HIDE_MS = 8000;

export function useDrawHint(placeId: string) {
  const [shown, setShown] = useState<{ placeId: string; visible: boolean } | null>(null);
  const visible = shown?.placeId === placeId && shown.visible;
  const shownFor = useRef<string | null>(null);

  useEffect(() => {
    let alive = true;
    AsyncStorage.getItem(KEY + placeId)
      .then((seen) => {
        if (alive) {
          shownFor.current = placeId;
          setShown({ placeId, visible: !seen });
        }
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [placeId]);

  const dismiss = useCallback(() => {
    setShown({ placeId, visible: false });
    if (shownFor.current)
      AsyncStorage.setItem(KEY + shownFor.current, "1").catch(() => {});
  }, [placeId]);

  useEffect(() => {
    if (!visible) return;
    const timer = setTimeout(dismiss, AUTO_HIDE_MS);
    return () => clearTimeout(timer);
  }, [visible, dismiss]);

  return { visible, dismiss };
}

/** 안내가 떠 있는 동안 그림 버튼을 살짝 두근거리게 감싸는 래퍼 */
export function DrawHintPulse({
  active,
  children,
}: {
  active: boolean;
  children: React.ReactNode;
}) {
  const [scale] = useState(() => new Animated.Value(1));
  useEffect(() => {
    if (!active) {
      scale.setValue(1);
      return;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(scale, {
          toValue: 1.15,
          duration: 550,
          useNativeDriver: true,
        }),
        Animated.timing(scale, {
          toValue: 1,
          duration: 550,
          useNativeDriver: true,
        }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [active, scale]);
  return (
    <Animated.View
      style={{
        transform: [{ scale }],
        borderRadius: 26,
        padding: active ? 2 : 0,
        margin: active ? -2 : 0,
        borderWidth: active ? 2 : 0,
        borderColor: "#F5DEA5",
      }}
    >
      {children}
    </Animated.View>
  );
}

/**
 * 헤더 바로 아래에 붙는 말풍선. 꼬리가 그림 버튼을 가리킵니다.
 * arrowRight: 헤더 오른쪽 끝에서 그림 버튼 가운데까지의 거리(px)
 */
export function DrawHintBubble({
  visible,
  onClose,
  arrowRight = 90,
}: {
  visible: boolean;
  onClose: () => void;
  arrowRight?: number;
}) {
  const [opacity] = useState(() => new Animated.Value(0));
  useEffect(() => {
    if (visible)
      Animated.timing(opacity, {
        toValue: 1,
        duration: 250,
        useNativeDriver: true,
      }).start();
  }, [visible, opacity]);
  if (!visible) return null;
  const right = 12;
  return (
    <Animated.View
      pointerEvents="box-none"
      style={{
        position: "absolute",
        top: "100%",
        right,
        marginTop: 8,
        maxWidth: 260,
        opacity,
        zIndex: 20,
        elevation: 20,
      }}
    >
      {/* 말풍선 꼬리 */}
      <View
        style={{
          position: "absolute",
          top: -7,
          right: arrowRight - right - 8,
          width: 16,
          height: 16,
          backgroundColor: "#FFFCF7",
          transform: [{ rotate: "45deg" }],
          borderRadius: 3,
        }}
      />
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="그림 버튼 안내 닫기"
        accessibilityHint="대화를 나눈 뒤 오른쪽 위 그림 버튼을 누르면 오늘 대화가 그림으로 그려져요"
        onPress={onClose}
        style={{
          backgroundColor: "#FFFCF7",
          borderRadius: 16,
          paddingVertical: 12,
          paddingHorizontal: 14,
          shadowColor: "#000",
          shadowOpacity: 0.18,
          shadowRadius: 10,
          shadowOffset: { width: 0, height: 4 },
        }}
      >
        <Text style={{ fontSize: 14, lineHeight: 20, color: "#2F3A2E" }}>
          🎨 대화를 나눈 뒤{" "}
          <Text style={{ fontWeight: "700", color: "#526E46" }}>
            이 버튼을 누르면
          </Text>
          {"\n"}오늘 나눈 대화가 그림으로 그려져요!
        </Text>
        <Text
          style={{
            marginTop: 6,
            fontSize: 12,
            color: "#8A918A",
            textAlign: "right",
          }}
        >
          눌러서 닫기
        </Text>
      </Pressable>
    </Animated.View>
  );
}
