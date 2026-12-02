import type { ConfigContext, ExpoConfig } from "expo/config";

export default ({ config }: ConfigContext): ExpoConfig => {
  if (process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT !== "1") {
    return config as ExpoConfig;
  }
  const next = process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "next";
  return {
    ...config,
    name: next ? "마음이 머무는 곳 다음 개발" : "마음이 머무는 곳 개발",
    slug: next ? "maeum-next-development" : "maeum-local-development",
    scheme: next ? "maeumnextdev" : "maeumdev",
    ios: { ...config.ios, bundleIdentifier: next ? "com.taehyun.park.maeum2nd.nextdev" : "com.taehyun.park.maeum2nd.dev" },
    android: { ...config.android, package: next ? "com.taehyun.park.maeum2nd.nextdev" : "com.taehyun.park.maeum2nd.dev" },
  };
};
