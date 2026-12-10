import { configuredApp, type Auth } from "@prayerpath/auth";
import { nativeAuth } from "@prayerpath/auth/native";
import * as SecureStore from "expo-secure-store";
import { firebaseConfig } from "./firebase-config";
import { createSecureStorage } from "./secure-storage";

let auth: Auth | null | undefined;
export function clientAuth() {
  if (auth !== undefined) return auth;
  const app = configuredApp(firebaseConfig);
  auth = app ? nativeAuth(app, createSecureStorage(SecureStore)) : null;
  return auth;
}
