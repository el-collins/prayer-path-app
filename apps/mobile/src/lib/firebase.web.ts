import { configuredApp, getAuth } from "@prayerpath/auth";
import { firebaseConfig } from "./firebase-config";
export function clientAuth() {
  const app = configuredApp(firebaseConfig);
  return app ? getAuth(app) : null;
}
