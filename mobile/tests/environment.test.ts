import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import test from "node:test";
import appConfig from "../app.config";
import type { ConfigContext } from "expo/config";

test("local development gives the app separate identities and preserves the base config", () => {
  const previous = process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT;
  const previousInstance = process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE;
  const config = {
    name: "Original app",
    slug: "original-app",
    scheme: "original",
    ios: { bundleIdentifier: "original.ios" },
    android: { package: "original.android" },
    extra: { marker: "preserved" },
  };
  const snapshot = structuredClone(config);
  const context: ConfigContext = {
    config,
    projectRoot: process.cwd(),
    staticConfigPath: null,
    packageJsonPath: `${process.cwd()}/package.json`,
  };
  try {
    delete process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT;
    delete process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE;
    assert.deepEqual(appConfig(context), snapshot);
    process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT = "1";
    const development = appConfig(context);
    assert.notEqual(development.slug, config.slug);
    assert.notEqual(development.scheme, config.scheme);
    assert.notEqual(development.ios?.bundleIdentifier, config.ios.bundleIdentifier);
    assert.notEqual(development.android?.package, config.android.package);
    assert.deepEqual(development.extra, config.extra);
    process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE = "next";
    const next = appConfig(context);
    assert.notEqual(next.slug, development.slug);
    assert.notEqual(next.scheme, development.scheme);
    assert.notEqual(next.ios?.bundleIdentifier, development.ios?.bundleIdentifier);
    assert.notEqual(next.android?.package, development.android?.package);
    assert.deepEqual(next.extra, config.extra);
    process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE = "integration";
    const integration = appConfig(context);
    for (const other of [config, development, next]) {
      assert.notEqual(integration.slug, other.slug);
      assert.notEqual(integration.scheme, other.scheme);
      assert.notEqual(integration.android?.package, other.android?.package);
      assert.notEqual(integration.ios?.bundleIdentifier, other.ios?.bundleIdentifier);
    }
    assert.deepEqual(integration.extra, config.extra);
    process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE = "final";
    const final = appConfig(context);
    assert.equal(final.name, "마음이 머무는 곳");
    for (const other of [config, development, next, integration]) {
      assert.notEqual(final.slug, other.slug);
      assert.notEqual(final.scheme, other.scheme);
      assert.notEqual(final.android?.package, other.android?.package);
      assert.notEqual(final.ios?.bundleIdentifier, other.ios?.bundleIdentifier);
    }
    assert.deepEqual(config, snapshot);
  } finally {
    if (previousInstance === undefined) delete process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE;
    else process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE = previousInstance;
    if (previous === undefined) delete process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT;
    else process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT = previous;
  }
});

test("development storage cannot read or clear the original app namespace", () => {
  const prefixes = ["", "1", "next", "integration", "final"].map((flag) => {
    const child = spawnSync(
      process.execPath,
      ["--import", "tsx", "--eval", 'process.stdout.write(require("./src/config/environment.ts").STORAGE_PREFIX)'],
      { encoding: "utf8", env: { ...process.env, EXPO_PUBLIC_LOCAL_DEVELOPMENT: ["next", "integration", "final"].includes(flag) ? "1" : flag, EXPO_PUBLIC_DEVELOPMENT_INSTANCE: ["next", "integration", "final"].includes(flag) ? flag : "" } },
    );
    assert.equal(child.status, 0, child.stderr);
    return child.stdout;
  });
  assert.equal(prefixes[0], "maeum2nd");
  assert.equal(prefixes[1], "maeum2nd.development");
  assert.equal(prefixes[2], "maeum2nd.development.next");
  assert.equal(prefixes[3], "maeum2nd.development.integration");
  assert.equal(prefixes[4], "maeum2nd.development.final");
  assert.equal(new Set(prefixes).size, 5);
  for (const suffix of ["api.token", "local.v1", "discussion.mock.v1"]) {
    assert.notEqual(`${prefixes[0]}.${suffix}`, `${prefixes[1]}.${suffix}`);
  }
});
