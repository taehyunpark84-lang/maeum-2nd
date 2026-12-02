import assert from "node:assert/strict";
import test from "node:test";
import {
  AccountSettings,
  checkedAccount,
} from "../src/services/accountSettings";
import { isEmotionEvent, recentEmotionText } from "../src/services/chatEmotion";
import type { Account, EmotionReferenceEvent } from "../src/services/api";
const account = (value = false, id = "A"): Account => ({
  id,
  nickname: id,
  gender: "male",
  show_history: false,
  ai_mode: "openai",
  chat_emotion_reference_enabled: value,
});
function deferred<T>() {
  let resolve!: (v: T) => void, reject!: (e: unknown) => void;
  const promise = new Promise<T>((a, b) => {
    resolve = a;
    reject = b;
  });
  return { promise, resolve, reject };
}
const tick = () => new Promise((resolve) => setImmediate(resolve));

test("strict boolean response validation distinguishes old and broken servers", () => {
  for (const value of [null, "false", 0, 1, {}, []])
    assert.throws(() =>
      checkedAccount({ ...account(), chat_emotion_reference_enabled: value }),
    );
  const old = account();
  delete old.chat_emotion_reference_enabled;
  assert.equal(checkedAccount(old).chat_emotion_reference_enabled, undefined);
  assert.throws(() => checkedAccount(account(false, "B"), "A"));
});
test("ON and explicit OFF commit once and snapshot gates direct sends while saving", async () => {
  let saved = account();
  let calls = 0;
  const wait = deferred<Account>();
  const c = new AccountSettings(
    async (method, patch) => {
      calls++;
      if (calls === 1) return wait.promise;
      saved = { ...saved, ...patch };
      return saved;
    },
    (a) => {
      saved = a;
    },
    () => {},
  );
  c.activate(saved);
  const pending = c.save({ chat_emotion_reference_enabled: true });
  assert.equal(c.getSnapshot().status, "saving");
  assert.equal(c.getSnapshot().account?.chat_emotion_reference_enabled, false);
  assert.equal(c.snapshot(), null);
  await c.save({ chat_emotion_reference_enabled: false });
  assert.equal(calls, 1);
  wait.resolve(account(true));
  await pending;
  assert.equal(c.snapshot()?.enabled, true);
  await c.save({ chat_emotion_reference_enabled: false });
  assert.equal(c.snapshot()?.enabled, false);
});
for (const committed of [false, true])
  test(`lost PATCH response reconciles server committed=${committed} without retry`, async () => {
    const calls: string[] = [];
    const c = new AccountSettings(
      async (method) => {
        calls.push(method);
        if (method === "PATCH") throw new Error("lost response");
        return account(committed);
      },
      () => {},
      () => {},
    );
    c.activate(account());
    await c.save({ chat_emotion_reference_enabled: true });
    assert.deepEqual(calls, ["PATCH", "GET"]);
    assert.equal(c.snapshot()?.enabled, committed);
    assert.equal(c.getSnapshot().status, "ready");
    if (!committed)
      assert.match(c.getSnapshot().error, /現在|현재 확인된 서버 값/);
  });
test("failed reconciliation stays unknown; draft/retry gating resumes only after GET", async () => {
  let online = false,
    calls = 0;
  const c = new AccountSettings(
    async () => {
      calls++;
      if (!online) throw new Error("offline");
      return account(true);
    },
    () => {},
    () => {},
  );
  c.activate(account());
  await c.save({ chat_emotion_reference_enabled: true });
  assert.equal(c.getSnapshot().status, "unknown");
  assert.equal(c.snapshot(), null);
  await c.save({ chat_emotion_reference_enabled: false });
  assert.equal(calls, 2);
  online = true;
  await c.refresh();
  assert.equal(c.snapshot()?.enabled, true);
});
test("profile mutations serialize; old GET cannot overwrite a newer mutation", async () => {
  let saved = account();
  const get = deferred<Account>();
  let calls = 0;
  const c = new AccountSettings(
    async (method, patch) => {
      calls++;
      if (method === "GET") return get.promise;
      return { ...saved, ...patch };
    },
    (a) => (saved = a),
    () => {},
  );
  c.activate(saved);
  const load = c.refresh();
  await c.save({ gender: "female" });
  assert.equal(calls, 1);
  get.resolve(account());
  await load;
  await c.save({ gender: "female" });
  await c.save({ chat_emotion_reference_enabled: true });
  assert.equal(saved.gender, "female");
  assert.equal(saved.chat_emotion_reference_enabled, true);
});
test("sheet close/room change keeps shared pending state; queued reentry refresh follows save", async () => {
  let calls = 0;
  const write = deferred<Account>();
  const c = new AccountSettings(
    async (method) => {
      calls++;
      return method === "PATCH" ? write.promise : account(true);
    },
    () => {},
    () => {},
  );
  c.activate(account());
  const save = c.save({ chat_emotion_reference_enabled: true });
  const reopened = c;
  await reopened.save({ chat_emotion_reference_enabled: true });
  await reopened.refresh();
  assert.equal(calls, 1);
  assert.equal(reopened.getSnapshot().status, "saving");
  write.resolve(account(true));
  await save;
  await tick();
  assert.equal(calls, 2);
  assert.equal(c.snapshot()?.enabled, true);
});
test("account epoch discards delayed PATCH, GET, and chat callbacks after switching", async () => {
  const wait = deferred<Account>();
  let published = account();
  const c = new AccountSettings(
    () => wait.promise,
    (a) => (published = a),
    () => {},
  );
  c.activate(account());
  const chat = c.snapshot()!;
  const pending = c.save({ chat_emotion_reference_enabled: true });
  c.activate(account(false, "B"));
  wait.resolve(account(true));
  await pending;
  assert.equal(published.id, "B");
  assert.equal(c.snapshot()?.enabled, false);
  assert.equal(c.isCurrent(chat), false);
});
test("401 expires without reconciliation or cross-account retry", async () => {
  let expired = 0,
    calls = 0;
  const c = new AccountSettings(
    async () => {
      calls++;
      throw { status: 401 };
    },
    () => {},
    () => expired++,
  );
  c.activate(account());
  await c.save({ chat_emotion_reference_enabled: true });
  assert.equal(expired, 1);
  assert.equal(calls, 1);
  assert.equal(c.snapshot(), null);
});
test("missing field means unsupported but chat is allowed; malformed field requires confirmation", async () => {
  const old = account();
  delete old.chat_emotion_reference_enabled;
  let calls = 0;
  const c = new AccountSettings(
    async () => {
      calls++;
      return old;
    },
    () => {},
    () => {},
  );
  c.activate(old);
  assert.equal(c.getSnapshot().status, "unsupported");
  assert.equal(c.snapshot()?.enabled, undefined);
  await c.save({ chat_emotion_reference_enabled: true });
  assert.equal(calls, 0);
  c.activate({ ...account(), chat_emotion_reference_enabled: "false" });
  assert.equal(c.getSnapshot().status, "unknown");
  assert.equal(c.snapshot(), null);
});
test("PATCH response wrong boolean or account is reconciled and never shown as success", async () => {
  const c = new AccountSettings(
    async (method) =>
      method === "PATCH" ? account(true, "B") : account(false),
    () => {},
    () => {},
  );
  c.activate(account());
  await c.save({ chat_emotion_reference_enabled: true });
  assert.equal(c.snapshot()?.enabled, false);
  assert.match(c.getSnapshot().error, /다릅니다/);
});
test("new app/login restores server preference without local boolean storage", async () => {
  const c = new AccountSettings(
    async () => account(true),
    () => {},
    () => {},
  );
  assert.equal(c.snapshot(), null);
  c.activate(account(true));
  assert.equal(c.snapshot()?.enabled, true);
  c.reset();
  assert.equal(c.snapshot(), null);
});
test("in-flight chat snapshot remains fixed through ON→OFF and OFF→ON writes", async () => {
  let saved = account(true);
  const c = new AccountSettings(
    async (_m, p) => ({ ...saved, ...p }),
    (a) => (saved = a),
    () => {},
  );
  c.activate(saved);
  const first = c.snapshot()!;
  await c.save({ chat_emotion_reference_enabled: false });
  assert.equal(first.enabled, true);
  assert.equal(c.snapshot()?.enabled, false);
  assert.equal(c.isCurrent(first), true);
  const second = c.snapshot()!;
  await c.save({ chat_emotion_reference_enabled: true });
  assert.equal(second.enabled, false);
  assert.equal(c.snapshot()?.enabled, true);
});
const event: EmotionReferenceEvent = {
  type: "emotion_reference",
  request_id: "req",
  session_id: "room",
  enabled: true,
  threshold: 0.7,
  emotion: "불안",
  confidence: 0.7,
  included: true,
  reason: "included",
  elapsed_ms: 3,
};
test("debug status separates pending/done/error, four decimals, missing events, and reused history", () => {
  assert.equal(isEmotionEvent(event), true);
  assert.equal(isEmotionEvent({ ...event, confidence: "0.7" }), false);
  assert.match(recentEmotionText({ phase: "pending", event }), /처리 중/);
  assert.match(
    recentEmotionText({ phase: "done", event }),
    /0.7000 · 참고 포함 답변 완료/,
  );
  assert.match(
    recentEmotionText({ phase: "failed", event }),
    /감정 참고 준비됨 · 답변 실패/,
  );
  assert.match(recentEmotionText({ phase: "done" }), /처리 정보 미수신/);
  assert.match(
    recentEmotionText({
      phase: "done",
      event: {
        ...event,
        reason: "below_threshold",
        confidence: 0.6999,
        included: false,
      },
    }),
    /0.6999 · 기준 미달/,
  );
  assert.match(
    recentEmotionText({
      phase: "done",
      event: {
        ...event,
        reason: "reused_response",
        threshold: null,
        included: null,
        emotion: null,
        confidence: null,
      },
    }),
    /이력 미확인/,
  );
});

test("delayed GET from the previous account cannot publish over the next account", async () => {
  const wait = deferred<Account>();
  let published = account();
  const c = new AccountSettings(
    () => wait.promise,
    (a) => (published = a),
    () => {},
  );
  c.activate(account());
  const load = c.refresh();
  c.activate(account(true, "B"));
  wait.resolve(account(false));
  await load;
  assert.equal(published.id, "B");
  assert.equal(c.snapshot()?.enabled, true);
});
test("ignored PATCH fields on an old server are unsupported, never a saved ON", async () => {
  const old = account();
  delete old.chat_emotion_reference_enabled;
  const c = new AccountSettings(
    async () => old,
    () => {},
    () => {},
  );
  c.activate(account());
  await c.save({ chat_emotion_reference_enabled: true });
  assert.equal(c.getSnapshot().status, "unsupported");
  assert.equal(c.snapshot()?.enabled, undefined);
});
test("explicit retry only follows the user action and recheck preserves mismatched intent", async () => {
  let calls = 0,
    saved = account(),
    first = true;
  const c = new AccountSettings(
    async (method, patch) => {
      calls++;
      if (method === "PATCH" && first) {
        first = false;
        throw new Error("lost");
      }
      if (method === "PATCH") saved = { ...saved, ...patch };
      return saved;
    },
    () => {},
    () => {},
  );
  c.activate(saved);
  await c.save({ chat_emotion_reference_enabled: true });
  assert.equal(c.canRetry(), true);
  await c.refresh();
  assert.match(c.getSnapshot().error, /다릅니다/);
  assert.equal(c.canRetry(), true);
  assert.equal(calls, 3);
  await c.retry();
  assert.equal(c.snapshot()?.enabled, true);
  assert.equal(c.canRetry(), false);
});
