import * as firebaseAuth from "firebase/auth";
import type { Auth, Persistence } from "firebase/auth";
import type { FirebaseApp } from "firebase/app";

export type NativeStorage = {
  getItem(key: string): Promise<string | null>;
  setItem(key: string, value: string): Promise<void>;
  removeItem(key: string): Promise<void>;
};

export function nativeAuth(app: FirebaseApp, storage: NativeStorage): Auth {
  // Firebase selects its RN implementation through Metro's react-native condition.
  // Its default web declarations omit this platform-specific export.
  const native = firebaseAuth as typeof firebaseAuth & {
    getReactNativePersistence(storage: NativeStorage): Persistence;
  };
  try {
    return native.initializeAuth(app, {
      persistence: native.getReactNativePersistence(storage),
    });
  } catch (error) {
    if (
      typeof error === "object" &&
      error !== null &&
      "code" in error &&
      error.code === "auth/already-initialized"
    )
      return native.getAuth(app);
    throw error;
  }
}
