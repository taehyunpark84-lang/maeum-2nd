import assert from "node:assert/strict";
import test from "node:test";
import manifest from "../app.json";
import { APP_VERSION, clientHeaders } from "../src/config/clientVersion";

test("release uses a new app and native build version", () => {
  assert.equal(APP_VERSION, "1.1.0");
  assert.equal(manifest.expo.android.versionCode, 2);
  assert.equal(manifest.expo.ios.buildNumber, "2");
});

test("login and authenticated requests both carry the app version", () => {
  assert.deepEqual(clientHeaders(), { "X-Maeum-App-Version": APP_VERSION });
  assert.deepEqual(clientHeaders("synthetic-token"), {
    "X-Maeum-App-Version": APP_VERSION,
    Authorization: "Bearer synthetic-token",
  });
  assert.equal(clientHeaders().Authorization, undefined);
});
