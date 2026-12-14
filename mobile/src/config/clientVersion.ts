import manifest from "../../app.json";

export const APP_VERSION = manifest.expo.version;

// Also used for unauthenticated login/register and protected image/download requests.
export function clientHeaders(token = ""): Record<string, string> {
  return {
    "X-Maeum-App-Version": APP_VERSION,
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}
