import type { ConfigContext, ExpoConfig } from "expo/config";

export default ({ config }: ConfigContext): ExpoConfig => {
  if (process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT !== "1") {
    return config as ExpoConfig;
  }
  const final = process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "final";
  const next = process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "next";
  const integration = process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "integration";
  return {
    ...config,
    name: "마음이 머무는 곳",
    slug: final ? "maeum-final-development" : integration ? "maeum-integration" : next ? "maeum-next-development" : "maeum-local-development",
    scheme: final ? "maeumfinaldev" : integration ? "maeumintegration" : next ? "maeumnextdev" : "maeumdev",
    ios: { ...config.ios, bundleIdentifier: final ? "com.taehyun.park.maeum2nd.finaldev" : integration ? "com.taehyun.park.maeum2nd.integration" : next ? "com.taehyun.park.maeum2nd.nextdev" : "com.taehyun.park.maeum2nd.dev" },
    android: { ...config.android, package: final ? "com.taehyun.park.maeum2nd.finaldev" : integration ? "com.taehyun.park.maeum2nd.integration" : next ? "com.taehyun.park.maeum2nd.nextdev" : "com.taehyun.park.maeum2nd.dev" },
  };
};
