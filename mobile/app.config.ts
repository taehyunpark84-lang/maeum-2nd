import type { ConfigContext, ExpoConfig } from "expo/config";

export default ({ config }: ConfigContext): ExpoConfig => {
  if (process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT !== "1") {
    return config as ExpoConfig;
  }
  const next = process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "next";
  const integration = process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "integration";
  return {
    ...config,
    name: integration ? "마음이 머무는 곳 통합 검증" : next ? "마음이 머무는 곳 다음 개발" : "마음이 머무는 곳 개발",
    slug: integration ? "maeum-integration" : next ? "maeum-next-development" : "maeum-local-development",
    scheme: integration ? "maeumintegration" : next ? "maeumnextdev" : "maeumdev",
    ios: { ...config.ios, bundleIdentifier: integration ? "com.taehyun.park.maeum2nd.integration" : next ? "com.taehyun.park.maeum2nd.nextdev" : "com.taehyun.park.maeum2nd.dev" },
    android: { ...config.android, package: integration ? "com.taehyun.park.maeum2nd.integration" : next ? "com.taehyun.park.maeum2nd.nextdev" : "com.taehyun.park.maeum2nd.dev" },
  };
};
