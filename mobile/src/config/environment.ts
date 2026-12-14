// Expo inlines this explicit public variable when bundling the local development app.
export const STORAGE_PREFIX =
  process.env.EXPO_PUBLIC_LOCAL_DEVELOPMENT === "1"
    ? process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "final"
      ? "maeum2nd.development.final"
      : process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "integration"
      ? "maeum2nd.development.integration"
      : process.env.EXPO_PUBLIC_DEVELOPMENT_INSTANCE === "next"
      ? "maeum2nd.development.next"
      : "maeum2nd.development"
    : "maeum2nd";
