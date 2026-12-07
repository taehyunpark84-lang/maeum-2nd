import {
  useCallback,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import { router, useFocusEffect, useLocalSearchParams } from "expo-router";
import MainTabBar from "../../components/MainTabBar";
import LogoutButton from "../../components/LogoutButton";
import MyInfo from "./MyInfo";
import ConsentGate from "./ConsentGate";
import EmotionReport from "./EmotionReport";
import {
  CounselingSuggestionPopup,
  useCounselingSuggestion,
} from "./CounselingSuggestion";
import {
  ActivityIndicator,
  Alert,
  AppState,
  BackHandler,
  Pressable,
  ScrollView,
  type ScrollViewInstance,
  Text,
  TextInput,
  View,
} from "react-native";
import { Image } from "expo-image";
import { Ionicons } from "@expo/vector-icons";
import { SafeAreaView } from "react-native-safe-area-context";
import {
  useFonts,
  NanumMyeongjo_400Regular,
} from "@expo-google-fonts/nanum-myeongjo";
import {
  Button,
  Copy,
  Field,
  IconButton,
  Sheet,
  Title,
  styles,
} from "../../components/ui";
import { useAudioController } from "../../components/AmbientAudioProvider";
import { audioSources } from "../../config/assets";
import {
  api,
  ApiError,
  restoreToken,
  saveToken,
  requestId,
  type Account,
  type Artwork,
  type GenerationJob,
  type OnlineSession,
} from "../../services/api";
import { subscribeLogout } from "../../services/authEvents";
import ArtworkEditButton from "./ArtworkEditButton";
import { AccountSettings } from "../../services/accountSettings";
import { saveArtwork } from "../../services/saveArtwork";
import { publicationInput } from "../../services/publication";
import PlaceCards from "../PlaceCards";
import AuthScreen from "./AuthScreen";
import OnlineChat from "./OnlineChat";
import ArtworkDeleteButton from "./ArtworkDeleteButton";
import ArtworkHistory from "./ArtworkHistory";
import CommunityFeed from "./CommunityFeed";
import Counseling from "./Counseling";
import JobStatus from "./JobStatus";
import ArtworkImage, { useImageViewport } from "./ArtworkImage";
import type { PlaceId } from "../../types";

export default function OnlineApp() {
  const routeParams = useLocalSearchParams<{ tab?: string }>();
  const [shareOpen, setShareOpen] = useState(false);
  const [shareTitle, setShareTitle] = useState("");
  const [shareCaption, setShareCaption] = useState("");
  const [shareAnonymous, setShareAnonymous] = useState(true);
  const [sharePoem, setSharePoem] = useState(false);
  const [sharePoemText, setSharePoemText] = useState("");
  const [feedVersion, setFeedVersion] = useState(0);
  const [historyArt, setHistoryArt] = useState<Artwork | null>(null);
  const [account, setAccount] = useState<Account | null>(null);
  const [profileControl] = useState(
    () =>
      new AccountSettings(
        (method, patch) => api("/me", method, patch),
        setAccount,
        () => {},
      ),
  );
  const [reportAccountId, setReportAccountId] = useState<string | null>(null);
  const reportOpen = !!account && reportAccountId === account.id;
  const counselingHint = useCounselingSuggestion(account?.id ?? null);
  const profileState = useSyncExternalStore(
    profileControl.subscribe,
    profileControl.getSnapshot,
  );
  const galleryScroll = useRef<ScrollViewInstance>(null);
  const imageViewport = useImageViewport(galleryScroll);
  const [imageScope, setImageScope] = useState("");
  useEffect(
    () => () => {
      void Image.clearMemoryCache().catch(() => {});
      void Image.clearDiskCache().catch(() => {});
    },
    [account?.id],
  );
  const [ready, setReady] = useState(false);
  const [tab, setTab] = useState<
    "places" | "feed" | "counseling" | "gallery" | "me"
  >("places");
  useFocusEffect(
    useCallback(() => {
      if (
        routeParams.tab === "gallery" ||
        routeParams.tab === "places" ||
        routeParams.tab === "feed" ||
        routeParams.tab === "counseling" ||
        routeParams.tab === "me"
      )
        setTab(routeParams.tab);
    }, [routeParams.tab]),
  );
  const [artworks, setArtworks] = useState<Artwork[]>([]);
  const [jobs, setJobs] = useState<GenerationJob[]>([]);
  const [selected, setSelected] = useState<PlaceId>("forest");
  const [chat, setChat] = useState<OnlineSession | null>(null);
  const [art, setArt] = useState<Artwork | null>(null);
  const [preview, setPreview] = useState<{
    sessionId: string;
    previewId: string;
    summary: string;
    requestId: string;
  } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [editing, setEditing] = useState<{
    id: string;
    title: string;
    instruction: string;
    requestId: string;
  } | null>(null);
  const [fontsLoaded] = useFonts({ PoemFont: NanumMyeongjo_400Regular });
  const actionLock = useRef(false);
  // 대화가 짧을 때 안내 창은 방문(세션)마다 한 번만 띄웁니다.
  const shortNoticeShown = useRef(new Set<string>());
  const leaving = useRef(false);
  const epoch = useRef(0);
  useEffect(
    () => () => {
      epoch.current++;
      profileControl.reset();
    },
    [profileControl],
  );
  useEffect(
    () =>
      subscribeLogout(() => {
        epoch.current++;
        profileControl.reset();
        setAccount(null);
        setReportAccountId(null);
        setChat(null);
        setArt(null);
        setHistoryArt(null);
        setPreview(null);
        setEditing(null);
        setShareOpen(false);
        setArtworks([]);
        setJobs([]);
      }),
    [profileControl],
  );
  const audio = useAudioController();
  const activeJob = jobs.find((job) =>
    ["queued", "running"].includes(job.status),
  );
  const generationBusy = !!activeJob || busy;
  // 이번 방문(대화 세션)에서 접수한 그림 작업: 세션 id -> 작업 id.
  // 그림을 그린 방은 나갈 때 '그림으로 남길까요?'를 다시 묻지 않습니다(실패한 그림은 제외).
  const drawnInVisit = useRef(new Map<string, string>());

  const refresh = useCallback(async () => {
    const version = epoch.current;
    const [nextArtworks, nextJobs] = await Promise.all([
      api<Artwork[]>("/diaries"),
      api<GenerationJob[]>("/jobs"),
    ]);
    if (version !== epoch.current) return;
    setArtworks(nextArtworks);
    setArt((current) =>
      current && nextArtworks.some((item) => item.id === current.id)
        ? current
        : null,
    );
    setHistoryArt((current) =>
      current && nextArtworks.some((item) => item.id === current.id)
        ? current
        : null,
    );
    setJobs(nextJobs);
  }, []);
  const authenticate = useCallback(async () => {
    profileControl.reset();
    const generation = ++epoch.current;
    const user = await api<Account>("/me");
    await refresh();
    if (generation !== epoch.current) return;
    // 이미지 캐시만 로그인마다 분리합니다. 인증 처리 자체는 그대로입니다.
    setImageScope(`${user.id}-${Date.now()}-${Math.random()}`);
    setAccount(user);
    profileControl.activate(user);
  }, [refresh, profileControl]);
  useEffect(() => {
    restoreToken()
      .then(async (exists) => {
        if (exists) await authenticate();
      })
      .catch((e) => {
        setError(e instanceof Error ? e.message : "연결 실패");
      })
      .finally(() => setReady(true));
  }, [authenticate]);
  useEffect(() => {
    if (!account) return;
    let running = false;
    let alive = true;
    async function poll() {
      if (running || AppState.currentState === "background") return;
      running = true;
      try {
        await refresh();
      } catch (e) {
        if (alive && e instanceof ApiError && e.status === 401) {
          epoch.current++;
          profileControl.reset();
          setAccount(null);
          setChat(null);
          setArt(null);
          setHistoryArt(null);
          setPreview(null);
          setArtworks([]);
          setJobs([]);
          await saveToken("");
        } else if (alive)
          setError("서버 상태를 확인하지 못했어요. 자동으로 다시 연결합니다.");
      } finally {
        running = false;
      }
    }
    const interval = setInterval(() => void poll(), 4000);
    const sub = AppState.addEventListener("change", (state) => {
      if (state === "active") void poll();
    });
    return () => {
      alive = false;
      clearInterval(interval);
      sub.remove();
    };
  }, [account, refresh, profileControl]);
  useEffect(() => {
    const id = chat?.place_id ?? null;
    audio.select(id, id ? audioSources[id] : null);
  }, [audio, chat]);
  useEffect(() => () => audio.dispose(), [audio]);
  useFocusEffect(
    useCallback(() => {
      const sub = BackHandler.addEventListener("hardwareBackPress", () => {
        if (historyArt) {
          setHistoryArt(null);
          return true;
        }
        if (art) {
          setArt(null);
          return true;
        }
        if (tab !== "places" && !chat) {
          setTab("places");
          router.setParams({ tab: "places" });
          return true;
        }
        return false;
      });
      return () => sub.remove();
    }, [art, tab, chat, historyArt]),
  );

  useEffect(() => {
    profileControl.setExpiryHandler(() => {
      epoch.current++;
      profileControl.reset();
      setAccount(null);
      setChat(null);
      setArt(null);
      setHistoryArt(null);
      setPreview(null);
      setArtworks([]);
      setJobs([]);
      void saveToken("");
    });
  }, [profileControl]);
  useEffect(() => {
    const sub = AppState.addEventListener("change", (state) => {
      if (state === "active") void profileControl.refresh();
    });
    return () => sub.remove();
  }, [profileControl]);

  async function perform(action: () => Promise<void>) {
    if (actionLock.current) return;
    actionLock.current = true;
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : "요청에 실패했습니다.");
    } finally {
      actionLock.current = false;
      setBusy(false);
    }
  }
  async function enter(id: PlaceId) {
    await perform(async () => {
      const session = await api<OnlineSession>("/sessions", "POST", {
        place_id: id,
      });
      setSelected(id);
      setChat(session);
      await refresh();
    });
  }
  async function prepareDiary() {
    if (!chat || generationBusy) return;
    const id = chat.id;
    setReviewing(true);
    await perform(async () => {
      let result: { summary: string; preview_id: string };
      try {
        result = await api<{ summary: string; preview_id: string }>(
          `/sessions/${id}/preview`,
          "POST",
        );
      } catch (e) {
        const message =
          e instanceof Error ? e.message : "이야기를 준비하지 못했어요.";
        Alert.alert("그림을 준비하지 못했어요", message, [{ text: "확인" }]);
        throw e;
      }
      setPreview({
        sessionId: id,
        previewId: result.preview_id,
        summary: result.summary,
        requestId: requestId(),
      });
    });
    setReviewing(false);
  }
  // 이번 방문에서 아직 그림으로 남기지 않은 사용자 채팅 수(서버 기준)
  async function artStatus(id: string) {
    return api<{ user_messages: number; minimum: number }>(
      `/sessions/${encodeURIComponent(id)}/art-status`,
    );
  }
  // 그림 그리기 버튼: 사용자 채팅이 3개 미만이면 한 번만 안내하고, 다시 누르면 그대로 그립니다.
  // 화면에는 이전 방문 대화도 보이지만, 그림은 이번 방문 대화로만 그립니다.
  async function requestDiary() {
    if (!chat || generationBusy || reviewing) return;
    const id = chat.id;
    let status: { user_messages: number; minimum: number } | null = null;
    try {
      status = await artStatus(id);
    } catch {
      status = null; // 확인에 실패하면 안내 없이 바로 진행합니다.
    }
    if (status && status.user_messages === 0) {
      Alert.alert(
        "이번 대화가 아직 없어요",
        "그림은 이번에 방에 들어와서 나눈 대화로 그려요. 이야기를 조금 들려준 뒤 그려 보세요.",
        [{ text: "확인" }],
      );
      return;
    }
    if (
      status &&
      status.user_messages < status.minimum &&
      !shortNoticeShown.current.has(id)
    ) {
      shortNoticeShown.current.add(id);
      Alert.alert(
        "조금 더 이야기해 볼까요?",
        "조금 더 이야기한 뒤 그려 보세요 더 멋진 그림이 그려질겁니다",
        [{ text: "확인" }],
      );
      return;
    }
    await prepareDiary();
  }
  // 대화창 나가기: 그림으로 남기지 않은 대화가 충분하면(3개 이상) 한 번 더 물어봅니다.
  // 그림 그리기를 이미 눌러 접수했다면 남은 대화가 없으므로 묻지 않습니다.
  async function leaveChat() {
    if (!chat || leaving.current) return;
    const id = chat.id;
    if (activeJob || preview) {
      setChat(null); // 다른 그림을 만드는 중이면 지금은 새 그림을 접수할 수 없습니다.
      return;
    }
    const drawnJob = drawnInVisit.current.get(id);
    if (
      drawnJob &&
      jobs.find((job) => job.id === drawnJob)?.status !== "failed"
    ) {
      setChat(null); // 이번 방문에서 이미 그림을 그렸으면 묻지 않고 나갑니다.
      return;
    }
    leaving.current = true;
    let status: { user_messages: number; minimum: number } | null = null;
    try {
      status = await artStatus(id);
    } catch {
      status = null;
    } finally {
      leaving.current = false;
    }
    if (!status || status.user_messages < status.minimum) {
      setChat(null);
      return;
    }
    Alert.alert(
      "이번 대화를 그림으로 남길까요?",
      "대화창을 나가면 그림과 시를 그리실 수 없습니다",
      [
        { text: "계속 대화하기", style: "cancel" },
        {
          text: "그냥 나가기",
          style: "destructive",
          onPress: () => setChat(null),
        },
        { text: "그림으로 남기기", onPress: () => void prepareDiary() },
      ],
    );
  }
  async function generate() {
    if (!preview || activeJob) return;
    await perform(async () => {
      const job = await api<GenerationJob>("/jobs", "POST", {
        session_id: preview.sessionId,
        approved_summary: preview.summary,
        preview_id: preview.previewId,
        request_id: preview.requestId,
      });
      setJobs((current) => [job, ...current.filter((j) => j.id !== job.id)]);
      drawnInVisit.current.set(preview.sessionId, job.id);
      setPreview(null);
    });
  }
  async function openArtworkEditor(id: string) {
    if (generationBusy) return;
    const version = epoch.current;
    await perform(async () => {
      const original = await api<{
        id: string;
        title: string;
        approved_summary: string;
      }>(`/diaries/${encodeURIComponent(id)}/edit`);
      if (version !== epoch.current) return;
      setEditing({
        id: original.id,
        title: original.title,
        instruction: "",
        requestId: requestId(),
      });
    });
  }
  async function reviseArtwork() {
    if (!editing || activeJob) return;
    const version = epoch.current;
    await perform(async () => {
      const job = await api<GenerationJob>(
        `/diaries/${encodeURIComponent(editing.id)}/revise`,
        "POST",
        {
          request_id: editing.requestId,
          edit_instruction: editing.instruction,
        },
      );
      if (version !== epoch.current) return;
      setJobs((current) => [
        job,
        ...current.filter((item) => item.id !== job.id),
      ]);
      setEditing(null);
      setShareOpen(false);
      setFeedVersion((value) => value + 1);
    });
  }
  async function logout() {
    await perform(async () => {
      try {
        await api("/auth/logout", "POST");
      } catch (e) {
        if (!(e instanceof ApiError && e.status === 401)) throw e;
      }
      await saveToken("");
    });
  }
  async function deleteArtwork(id: string) {
    // 삭제 이전에 시작한 갤러리 폴링이 늦게 도착해 작품을 복원하지 않게 합니다.
    epoch.current++;
    try {
      await api(`/diaries/${encodeURIComponent(id)}`, "DELETE");
    } catch (e) {
      // 응답 유실 뒤 재시도했거나 다른 기기에서 이미 삭제했다면 완료 상태로 맞춥니다.
      if (!(e instanceof ApiError && e.status === 404)) throw e;
    }
    epoch.current++;
    setArtworks((current) => current.filter((item) => item.id !== id));
    setArt((current) => (current?.id === id ? null : current));
    setHistoryArt((current) => (current?.id === id ? null : current));
    setShareOpen(false);
    setFeedVersion((value) => value + 1);
    await refresh();
  }
  function confirmArtworkDelete(id: string) {
    Alert.alert(
      "작품을 삭제할까요?",
      "채팅방의 그림·시·작품 설명, 갤러리와 피드의 해당 작품이 함께 삭제됩니다. 되돌릴 수 없습니다.",
      [
        { text: "취소", style: "cancel" },
        {
          text: "삭제",
          style: "destructive",
          onPress: () => void perform(() => deleteArtwork(id)),
        },
      ],
    );
  }
  const poemStyle = {
    fontFamily: fontsLoaded ? "PoemFont" : undefined,
    fontSize: 21,
    lineHeight: 37,
    color: "#423C33",
    textAlign: "center" as const,
  };

  if (!ready)
    return (
      <SafeAreaView style={[styles.screen, { justifyContent: "center" }]}>
        <ActivityIndicator />
        <Copy>보관함을 열고 있어요…</Copy>
      </SafeAreaView>
    );
  async function publishArtwork() {
    if (!art) return;
    if (!shareTitle.trim()) {
      Alert.alert(
        "제목을 입력해 주세요",
        "작품 피드에 표시할 제목이 필요해요.",
      );
      return;
    }
    await perform(async () => {
      await api(
        "/posts",
        "POST",
        publicationInput(art, {
          title: shareTitle,
          caption: shareCaption,
          anonymous: shareAnonymous,
          includePoem: sharePoem,
          poem: sharePoemText,
        }),
      );
      setShareOpen(false);
      setArt(null);
      setFeedVersion((value) => value + 1);
      setTab("feed");
    });
  }

  if (!account)
    return (
      <AuthScreen
        onLogin={authenticate}
        logoFont={fontsLoaded ? "PoemFont" : undefined}
      />
    );
  return (
    <View style={{ flex: 1 }}>
      {historyArt && (
        <ArtworkHistory
          artwork={historyArt}
          onClose={() => setHistoryArt(null)}
        />
      )}
      {chat ? (
        <OnlineChat
          key={chat.id}
          imageScope={imageScope}
          account={account}
          profileControl={profileControl}
          profileState={profileState}
          session={chat}
          onBack={() => void leaveChat()}
          onDiary={() => void requestDiary()}
          generationBusy={generationBusy}
          activeJob={activeJob}
          reviewing={reviewing}
          poemFont={fontsLoaded ? "PoemFont" : undefined}
          mock={account.ai_mode === "mock"}
          onDeleteArtwork={deleteArtwork}
          onEditArtwork={(id) => void openArtworkEditor(id)}
          onHistoryCleared={(session) => {
            epoch.current++;
            setPreview(null);
            setChat(session);
            void refresh().catch(() =>
              setError("보관함을 새로 불러오지 못했어요."),
            );
          }}
        />
      ) : (
        <SafeAreaView style={styles.screen}>
          <View style={[styles.row, { padding: 16 }]}>
            {!art && <View style={{ width: 80 }} />}
            <View
              style={{ flex: 1, alignItems: art ? "flex-start" : "center" }}
            >
              {art ? (
                <Title>마음의 작품</Title>
              ) : (
                <>
                  <Ionicons name="leaf-outline" size={20} color="#526E45" />
                  <Text
                    style={{
                      fontFamily: fontsLoaded ? "PoemFont" : undefined,
                      fontSize: 24,
                      lineHeight: 34,
                      color: "#263D2D",
                      textAlign: "center",
                    }}
                  >
                    마음이 머무는 곳
                  </Text>
                </>
              )}
            </View>
            {art ? (
              <IconButton
                name="close"
                label="작품 닫기"
                onPress={() => setArt(null)}
              />
            ) : (
              <LogoutButton disabled={busy} onLogout={logout} />
            )}
          </View>
          <ScrollView
            ref={galleryScroll}
            onLayout={imageViewport.refresh}
            onContentSizeChange={imageViewport.refresh}
            onScroll={imageViewport.refresh}
            scrollEventThrottle={100}
            contentContainerStyle={[
              styles.content,
              tab === "gallery" && !art && { backgroundColor: "#E8E1D5" },
            ]}
          >
            {account.ai_mode === "mock" && (
              <Text style={styles.badge}>
                서버 시연 모드 · 실제 AI 생성 아님
              </Text>
            )}
            {error ? (
              <View style={styles.card}>
                <Copy>{error}</Copy>
                <Button
                  label="다시 불러오기"
                  secondary
                  disabled={busy}
                  onPress={() => void perform(refresh)}
                />
              </View>
            ) : null}
            {art ? (
              <>
                <View
                  style={{
                    backgroundColor: "#4E3D2D",
                    padding: 10,
                    borderWidth: 2,
                    borderColor: "#9D805D",
                  }}
                >
                  <View style={{ padding: 15, backgroundColor: "#FFFCF5" }}>
                    <ArtworkImage
                      key={art.id}
                      id={art.id}
                      scope={imageScope}
                      style={{ width: "100%", aspectRatio: 2 / 3 }}
                    />
                  </View>
                </View>
                <Title>{art.title}</Title>
                <Text selectable style={poemStyle}>
                  {art.poem}
                </Text>
                <Copy muted>{art.interpretation}</Copy>
                <Button
                  label="작품 피드에 공유하기"
                  icon="share-social-outline"
                  disabled={busy}
                  onPress={() => {
                    setShareTitle(art.title);
                    setShareCaption("");
                    setShareAnonymous(true);
                    setSharePoem(false); // 시 공유는 매번 기본 꺼짐
                    setSharePoemText(art.poem ?? "");
                    setShareOpen(true);
                  }}
                />
                <Button
                  label={busy ? "저장 중…" : "사진첩에 그림 저장"}
                  disabled={busy}
                  onPress={() =>
                    void perform(async () => {
                      const result = await saveArtwork(art.id);
                      Alert.alert("저장 완료", result);
                    })
                  }
                />
                <Button
                  label="이 작품의 대화 보기"
                  secondary
                  onPress={() => setHistoryArt(art)}
                />
                <View
                  style={{
                    flexDirection: "row",
                    justifyContent: "space-between",
                  }}
                >
                  <ArtworkEditButton
                    disabled={generationBusy}
                    onPress={() => void openArtworkEditor(art.id)}
                  />
                  <ArtworkDeleteButton
                    disabled={busy}
                    onPress={() => confirmArtworkDelete(art.id)}
                  />
                </View>
                <Copy muted>
                  시는 사진에 합성하지 않습니다. 사진첩에는 그림만 저장됩니다.
                </Copy>
              </>
            ) : (
              <>
                {(activeJob || (jobs[0] && jobs[0].status !== "completed")) && (
                  <JobStatus
                    job={activeJob || jobs[0]}
                    retryDisabled={generationBusy}
                    onRetry={() =>
                      void perform(async () => {
                        await api(`/jobs/${jobs[0].id}/retry`, "POST");
                        await refresh();
                      })
                    }
                  />
                )}
                {tab === "places" && (
                  <>
                    <Copy muted>
                      {account.nickname}님, 오늘은 어떤 공간에 머물까요?
                    </Copy>
                    <PlaceCards
                      selectedId={selected}
                      onSelect={(id) => {
                        if (!busy) void enter(id);
                      }}
                    />
                    {busy && <ActivityIndicator />}
                  </>
                )}
                {tab === "me" && (
                  <MyInfo
                    key={account.id}
                    account={account}
                    onSaved={(saved) => {
                      profileControl.activate(saved);
                      void counselingHint.check();
                    }}
                    onOpenReport={() => setReportAccountId(account?.id ?? null)}
                  />
                )}
                {tab === "feed" && (
                  <CommunityFeed
                    key={`${imageScope}-${feedVersion}`}
                    imageScope={imageScope}
                  />
                )}
                {tab === "counseling" && (
                  <Counseling
                    artworks={artworks}
                    imageScope={imageScope}
                    onBack={() => setTab("places")}
                  />
                )}
                {tab === "gallery" && (
                  <>
                    <Pressable
                      accessibilityRole="button"
                      accessibilityLabel="내 감정 리포트 보기"
                      onPress={() => setReportAccountId(account?.id ?? null)}
                      style={{
                        flexDirection: "row",
                        alignItems: "center",
                        gap: 12,
                        padding: 16,
                        borderRadius: 20,
                        backgroundColor: "#FFFCF7",
                      }}
                    >
                      <Ionicons
                        name="calendar-outline"
                        size={26}
                        color="#526E46"
                      />
                      <View style={{ flex: 1 }}>
                        <Text
                          style={{
                            fontSize: 16,
                            fontWeight: "700",
                            color: "#263D2D",
                          }}
                        >
                          내 감정 리포트
                        </Text>
                        <Text style={{ fontSize: 13, color: "#687168" }}>
                          감정 달력과 육각형으로 매일·매달 마음을 돌아봐요
                        </Text>
                      </View>
                      <Ionicons
                        name="chevron-forward"
                        size={20}
                        color="#687168"
                      />
                    </Pressable>
                    <View
                      style={{
                        alignItems: "center",
                        paddingVertical: 22,
                        borderBottomWidth: 1,
                        borderColor: "#B5A58B",
                      }}
                    >
                      <Text
                        style={{
                          letterSpacing: 4,
                          fontSize: 12,
                          color: "#77664F",
                        }}
                      >
                        MY PRIVATE GALLERY
                      </Text>
                      <Title>마음의 전시실</Title>
                      <Copy muted>당신의 이야기가 머무는 작은 미술관</Copy>
                    </View>
                    {!artworks.length && (
                      <View style={[styles.card, { padding: 36 }]}>
                        <Copy>
                          아직 걸린 작품이 없어요. 대화를 나눈 뒤 첫 그림일기를
                          만들어 보세요.
                        </Copy>
                      </View>
                    )}
                    <View
                      style={{
                        flexDirection: "row",
                        flexWrap: "wrap",
                        gap: 20,
                        justifyContent: "space-between",
                      }}
                    >
                      {artworks.map((item) => (
                        <Pressable
                          key={item.id}
                          accessibilityRole="button"
                          accessibilityLabel={`${item.title} 작품 열기`}
                          onPress={() => {
                            setShareOpen(false);
                            setArt(item);
                          }}
                          style={{ width: "46%", paddingVertical: 16 }}
                        >
                          <View
                            style={{
                              backgroundColor: "#68513B",
                              padding: 7,
                              borderWidth: 2,
                              borderColor: "#AD8A60",
                              boxShadow: "3px 8px 12px #3C302A40",
                            }}
                          >
                            <View
                              style={{
                                padding: 10,
                                backgroundColor: "#FFFCF5",
                              }}
                            >
                              <ArtworkImage
                                id={item.id}
                                scope={imageScope}
                                preview
                                viewport={imageViewport}
                                style={{ width: "100%", aspectRatio: 2 / 3 }}
                              />
                            </View>
                          </View>
                          <View
                            style={{
                              marginTop: 14,
                              padding: 8,
                              backgroundColor: "#F8F5ED",
                              alignSelf: "center",
                            }}
                          >
                            <Text
                              style={{
                                color: "#4C4032",
                                textAlign: "center",
                                fontSize: 14,
                              }}
                            >
                              {item.title}
                            </Text>
                            <Text
                              style={{
                                color: "#8C7E6F",
                                fontSize: 10,
                                textAlign: "center",
                                marginTop: 4,
                              }}
                            >
                              {new Date(item.created * 1000).toLocaleDateString(
                                "ko-KR",
                              )}
                            </Text>
                          </View>
                        </Pressable>
                      ))}
                    </View>
                  </>
                )}
              </>
            )}
          </ScrollView>
          {!art && (
            <MainTabBar
              active={tab}
              badges={{ counseling: counselingHint.badge }}
              onSelect={(value) =>
                value === "discussion"
                  ? router.push("/discussion")
                  : (setTab(value), router.setParams({ tab: value }))
              }
            />
          )}
        </SafeAreaView>
      )}
      {chat && error ? (
        <View style={{ padding: 10, backgroundColor: "#FFFCF7" }}>
          <Copy>{error}</Copy>
          <Button label="닫기" secondary onPress={() => setError("")} />
        </View>
      ) : null}
      {reviewing && !chat && (
        <View style={{ padding: 12, backgroundColor: "#FFFCF7" }}>
          <ActivityIndicator />
          <Copy>그림일기를 위한 대화 요약을 준비하고 있어요…</Copy>
        </View>
      )}
      {shareOpen && art && (
        <Sheet
          title="작품 소개하기"
          onClose={() => {
            if (!busy) setShareOpen(false);
          }}
        >
          <Copy>
            작품을 작품 피드에 공유할 수 있어요. 공개한 작품은 다른 회원에게
            보입니다.
          </Copy>
          <Copy muted>
            그림과 아래 제목·설명만 공개합니다. 시는 아래에서 고를 때만 함께
            공개되고, 원본 대화·해석은 공유하지 않습니다. 선택하지 않은 작품은
            비공개로 유지됩니다.
          </Copy>
          <View
            style={{
              alignItems: "center",
              padding: 12,
              backgroundColor: "#F0EDE4",
              borderRadius: 18,
            }}
          >
            <ArtworkImage
              id={art.id}
              scope={imageScope}
              style={{ width: 180, aspectRatio: 2 / 3 }}
            />
          </View>
          <Field
            label="제목"
            value={shareTitle}
            onChangeText={setShareTitle}
            maxLength={160}
            placeholder="작품 제목을 적어 주세요"
          />
          <Field
            label="추가 내용 · 선택"
            value={shareCaption}
            onChangeText={setShareCaption}
            maxLength={1200}
            multiline
            placeholder="작품에 담긴 마음을 소개해 보세요. 비워 두면 그림만 올라가요."
          />
          {art.poem ? (
            <View style={{ gap: 8 }}>
              <Pressable
                accessibilityRole="checkbox"
                accessibilityState={{ checked: sharePoem }}
                accessibilityLabel="시도 함께 공유하기"
                onPress={() => setSharePoem(!sharePoem)}
                style={{
                  flexDirection: "row",
                  alignItems: "center",
                  gap: 10,
                  minHeight: 44,
                }}
              >
                <Ionicons
                  name={sharePoem ? "checkbox" : "square-outline"}
                  size={22}
                  color={sharePoem ? "#526E46" : "#8A918A"}
                />
                <Text style={{ fontSize: 15, color: "#222922" }}>
                  시도 함께 공유하기
                </Text>
              </Pressable>
              {sharePoem && (
                <View
                  style={{
                    gap: 8,
                    padding: 14,
                    borderRadius: 16,
                    backgroundColor: "#F3F1EA",
                  }}
                >
                  <Text style={{ fontSize: 12, color: "#687168" }}>
                    공개될 시 · 직접 고칠 수 있어요. 이름이나 장소처럼 나를
                    알아볼 수 있는 내용은 지우거나 바꿔 주세요. 갤러리의 원래
                    시는 바뀌지 않아요.
                  </Text>
                  <TextInput
                    accessibilityLabel="공개할 시 수정"
                    value={sharePoemText}
                    onChangeText={setSharePoemText}
                    multiline
                    maxLength={2000}
                    editable={!busy}
                    textAlignVertical="top"
                    style={{
                      minHeight: 140,
                      padding: 12,
                      borderRadius: 12,
                      backgroundColor: "#FFFCF7",
                      borderWidth: 1,
                      borderColor: "#DAD6CB",
                      fontFamily: fontsLoaded ? "PoemFont" : undefined,
                      fontSize: 15,
                      lineHeight: 24,
                      color: "#263D2D",
                    }}
                  />
                  {sharePoemText !== art.poem ? (
                    <Pressable
                      accessibilityRole="button"
                      onPress={() => setSharePoemText(art.poem ?? "")}
                      style={{
                        alignSelf: "flex-end",
                        minHeight: 36,
                        justifyContent: "center",
                      }}
                    >
                      <Text style={{ fontSize: 13, color: "#526E46" }}>
                        원래 시로 되돌리기
                      </Text>
                    </Pressable>
                  ) : null}
                  {!sharePoemText.trim() ? (
                    <Text style={{ fontSize: 12, color: "#B4483F" }}>
                      비워 두면 원래 시가 그대로 올라가요. 시를 빼려면 위의
                      체크를 해제해 주세요.
                    </Text>
                  ) : null}
                </View>
              )}
            </View>
          ) : null}
          <View style={{ gap: 8 }}>
            <Copy>작성자 표시</Copy>
            <View style={[styles.row, { flexWrap: "wrap" }]}>
              <Button
                label="익명으로"
                secondary={!shareAnonymous}
                onPress={() => setShareAnonymous(true)}
              />
              <Button
                label={account?.nickname ?? "닉네임"}
                secondary={shareAnonymous}
                onPress={() => setShareAnonymous(false)}
              />
            </View>
          </View>
          <Button
            label={busy ? "공유하는 중…" : "작품 공유하기"}
            disabled={busy || !shareTitle.trim()}
            onPress={() => void publishArtwork()}
          />
        </Sheet>
      )}
      {preview && (
        <Sheet
          title="그림으로 남길 마음"
          avoidKeyboard
          onClose={() => {
            if (!busy) setPreview(null);
          }}
        >
          <Copy>
            이번에 방에 들어와서 나눈 대화로 만든 이야기예요. 확인하고 수정해
            주세요. 확인한 내용이 작품의 기준이 되며 이후 대화는 이번 작품에
            포함되지 않습니다. 방을 나가면 이 대화로는 그림과 시를 만들 수
            없어요.
          </Copy>
          <Field
            label="나의 이야기 · 비공개"
            value={preview.summary}
            onChangeText={(summary) =>
              setPreview((current) =>
                current ? { ...current, summary } : null,
              )
            }
            multiline
            maxLength={6000}
            editable={!busy}
          />
          <Copy muted>
            사건을 그대로 그리지 않고 분위기와 감정을 상징·색·구도로 자유롭게
            재해석합니다.
          </Copy>
          {error ? <Copy>{error}</Copy> : null}
          <Button
            label={busy ? "접수 중…" : "확인한 내용으로 작품 만들기"}
            disabled={generationBusy || !preview.summary.trim()}
            onPress={() => void generate()}
          />
        </Sheet>
      )}
      {editing && (
        <Sheet
          title="작품 수정"
          avoidKeyboard
          onClose={() => {
            if (!busy) setEditing(null);
          }}
        >
          <Copy>
            {editing.title}의 원본에서 바꿀 부분만 적어 주세요. 요청하지 않은
            인물·성별·의상·구도·배경·화풍은 유지하도록 편집합니다.
          </Copy>
          <ArtworkImage
            id={editing.id}
            scope={imageScope}
            style={{
              width: 140,
              maxWidth: "100%",
              aspectRatio: 2 / 3,
              alignSelf: "center",
              borderRadius: 12,
            }}
          />
          <Field
            label="그림에서 변경할 부분 · 비공개"
            placeholder="예: 같은 인물과 배경을 유지하고 머리카락만 더 짧게 해줘"
            multiline
            maxLength={6000}
            value={editing.instruction}
            editable={!busy}
            onChangeText={(instruction) =>
              setEditing((current) =>
                current ? { ...current, instruction } : null,
              )
            }
          />
          <Copy muted>
            원본 이미지를 기준으로 요청한 부분만 편집합니다. 제목과 시는
            유지합니다. 새 작품이 완성되면 원본과 기존 피드 게시물이 삭제되고,
            새 작품은 비공개로 보관됩니다. 실패하면 원본은 유지됩니다.
          </Copy>
          {error ? <Copy>{error}</Copy> : null}
          <Button
            label={busy ? "접수 중…" : "요청한 부분만 수정하기"}
            disabled={generationBusy || !editing.instruction.trim()}
            onPress={() => void reviseArtwork()}
          />
        </Sheet>
      )}
      {reportOpen && account && (
        <EmotionReport onClose={() => setReportAccountId(null)} />
      )}
      {account?.consent_required && (
        <ConsentGate
          account={account}
          onAgreed={(saved) => {
            profileControl.activate(saved);
            void counselingHint.check();
          }}
          onLogout={() => void logout()}
        />
      )}
      <CounselingSuggestionPopup
        visible={
          counselingHint.popup &&
          !chat &&
          !reportOpen &&
          !account?.consent_required
        }
        result={counselingHint.result}
        onLater={counselingHint.snooze}
        onOpenCounseling={() => {
          counselingHint.snooze();
          setArt(null);
          setTab("counseling");
          router.setParams({ tab: "counseling" });
        }}
      />
    </View>
  );
}
