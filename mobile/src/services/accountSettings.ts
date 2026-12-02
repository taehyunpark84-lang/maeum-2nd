/** Account-level profile coordinator: survives room/sheet replacement. No local boolean cache. */
import type { Account } from "./api";
export type ProfilePatch = Partial<
  Pick<Account, "gender" | "show_history" | "chat_emotion_reference_enabled">
>;
export type SettingStatus =
  "loading" | "ready" | "saving" | "unknown" | "unsupported";
export type ProfileState = {
  status: SettingStatus;
  account: Account | null;
  error: string;
  desired?: boolean;
  busy: boolean;
};
export function checkedAccount(raw: unknown, expected?: string): Account {
  if (!raw || typeof raw !== "object")
    throw new Error("계정 응답을 다시 확인해 주세요.");
  const a = raw as Account;
  if (typeof a.id !== "string" || (expected && a.id !== expected))
    throw new Error("계정이 변경되었습니다. 다시 확인해 주세요.");
  if (
    "chat_emotion_reference_enabled" in a &&
    typeof a.chat_emotion_reference_enabled !== "boolean"
  ) {
    throw new Error(
      "감정 참고 설정 응답이 올바르지 않습니다. 재확인해 주세요.",
    );
  }
  return a;
}
export type RequestSetting = {
  enabled?: boolean;
  epoch: number;
  accountId: string;
};
export class AccountSettings {
  private state: ProfileState = {
    status: "loading",
    account: null,
    error: "",
    busy: false,
  };
  private listeners = new Set<() => void>();
  private epoch = 0;
  private sequence = 0;
  private pending = false;
  private refreshQueued = false;
  private retryPatch: ProfilePatch | null = null;
  constructor(
    private request: (method: string, patch?: ProfilePatch) => Promise<unknown>,
    private onAccount: (account: Account) => void,
    private onExpired: () => void,
  ) {}
  setExpiryHandler(handler: () => void) {
    this.onExpired = handler;
  }
  canRetry() {
    return this.retryPatch !== null && this.state.status === "ready";
  }
  subscribe = (fn: () => void) => {
    this.listeners.add(fn);
    return () => {
      this.listeners.delete(fn);
    };
  };
  getSnapshot = () => this.state;
  private publish(patch: Partial<ProfileState>) {
    this.state = { ...this.state, ...patch };
    this.listeners.forEach((fn) => fn());
  }
  reset() {
    this.epoch++;
    this.sequence++;
    this.pending = false;
    this.refreshQueued = false;
    this.retryPatch = null;
    this.publish({
      status: "loading",
      account: null,
      error: "",
      desired: undefined,
      busy: false,
    });
  }
  activate(raw: unknown) {
    this.reset();
    const account = raw as Account;
    this.publish({ account });
    try {
      this.confirm(checkedAccount(raw));
    } catch (e) {
      this.publish({ status: "unknown", error: String((e as Error).message) });
    }
  }
  private confirm(account: Account, error = "") {
    this.onAccount(account);
    this.publish({
      account,
      status:
        typeof account.chat_emotion_reference_enabled === "boolean"
          ? "ready"
          : "unsupported",
      busy: false,
      error,
      desired: undefined,
    });
  }
  snapshot(): RequestSetting | null {
    if (
      this.pending ||
      !this.state.account ||
      !["ready", "unsupported"].includes(this.state.status)
    )
      return null;
    return {
      enabled:
        this.state.status === "ready"
          ? this.state.account.chat_emotion_reference_enabled
          : undefined,
      epoch: this.epoch,
      accountId: this.state.account.id,
    };
  }
  isCurrent(snapshot: RequestSetting) {
    return (
      snapshot.epoch === this.epoch &&
      snapshot.accountId === this.state.account?.id
    );
  }
  handleAuthError(e: unknown, snapshot: RequestSetting) {
    if (this.isCurrent(snapshot)) this.expired(e);
  }
  private expired(e: unknown) {
    if ((e as { status?: number })?.status === 401) {
      this.reset();
      this.onExpired();
      return true;
    }
    return false;
  }
  async refresh() {
    if (!this.state.account) return;
    if (this.pending) {
      this.refreshQueued = true;
      return;
    }
    this.pending = true;
    const epoch = this.epoch,
      seq = ++this.sequence,
      id = this.state.account.id;
    this.publish({ status: "loading", busy: true });
    try {
      const raw = await this.request("GET");
      if (epoch !== this.epoch || seq !== this.sequence) return;
      const next = checkedAccount(raw, id);
      const patch = this.retryPatch;
      const matches =
        patch &&
        Object.keys(patch).every(
          (k) =>
            next[k as keyof ProfilePatch] === patch[k as keyof ProfilePatch],
        );
      if (matches) this.retryPatch = null;
      this.confirm(
        next,
        patch && !matches
          ? "현재 확인된 서버 값이 요청한 값과 다릅니다. 재확인하거나 요청한 설정을 다시 저장해 주세요."
          : "",
      );
    } catch (e) {
      if (epoch !== this.epoch || seq !== this.sequence || this.expired(e))
        return;
      this.publish({
        status: "unknown",
        busy: false,
        error: "저장 상태 확인 필요 · 재확인해 주세요.",
      });
    } finally {
      if (epoch === this.epoch && seq === this.sequence) this.release();
    }
  }
  async save(patch: ProfilePatch) {
    if (
      this.pending ||
      !this.state.account ||
      !["ready", "unsupported"].includes(this.state.status)
    )
      return;
    if (
      "chat_emotion_reference_enabled" in patch &&
      this.state.status === "unsupported"
    )
      return;
    this.pending = true; // synchronous: duplicate events cannot race React rendering
    this.retryPatch = patch;
    const epoch = this.epoch,
      seq = ++this.sequence,
      id = this.state.account.id;
    const current = () => epoch === this.epoch && seq === this.sequence;
    this.publish({
      status: "saving",
      busy: true,
      desired: patch.chat_emotion_reference_enabled,
      error: "",
    });
    try {
      const raw = await this.request("PATCH", patch);
      if (!current()) return;
      const next = checkedAccount(raw, id);
      for (const key of Object.keys(patch) as (keyof ProfilePatch)[]) {
        if (next[key] !== patch[key])
          throw new Error("저장 응답을 재확인해야 합니다.");
      }
      this.retryPatch = null;
      this.confirm(next);
    } catch (e) {
      if (!current() || this.expired(e)) return;
      // A timed-out write may have committed or may still complete later. Never auto-retry it.
      this.publish({
        status: "unknown",
        error: "저장 상태 확인 필요 · 서버 값을 재확인하고 있어요.",
      });
      try {
        const raw = await this.request("GET");
        if (!current()) return;
        const next = checkedAccount(raw, id);
        const matches = Object.keys(patch).every(
          (k) =>
            next[k as keyof ProfilePatch] === patch[k as keyof ProfilePatch],
        );
        if (matches) this.retryPatch = null;
        this.confirm(
          next,
          matches
            ? "저장 응답이 끊겨 서버 값을 재확인했습니다."
            : "현재 확인된 서버 값이 요청한 값과 다릅니다. 지연된 저장이 나중에 반영될 수 있어요. 재확인하거나 명시적으로 다시 저장해 주세요.",
        );
      } catch (checkError) {
        if (!current() || this.expired(checkError)) return;
        this.publish({
          status: "unknown",
          busy: false,
          error: "저장 상태 확인 필요 · 연결 복구 후 재확인해 주세요.",
        });
      }
    } finally {
      if (current()) this.release();
    }
  }
  private release() {
    this.pending = false;
    if (this.refreshQueued) {
      this.refreshQueued = false;
      void this.refresh();
    }
  }
  retry = async () => {
    if (this.retryPatch) await this.save(this.retryPatch);
  };
}
