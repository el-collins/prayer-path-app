import { useEffect, useState } from "react";
import { Platform, Text, TextInput, View } from "react-native";
import {
  authErrorMessage,
  createUserWithEmailAndPassword,
  getRedirectResult,
  GoogleAuthProvider,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithRedirect,
  type Auth,
} from "@prayerpath/auth";
import { AccountButton } from "./account-button";
import { GoogleIcon } from "./google-icon";

export function AuthForm({ auth }: { auth: Auth }) {
  const [mode, setMode] = useState<"sign-in" | "sign-up" | "reset">("sign-in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (Platform.OS !== "web") return;
    getRedirectResult(auth).catch((error) => setMessage(authErrorMessage(error)));
  }, [auth]);

  function signInWithGoogle() {
    void signInWithRedirect(auth, new GoogleAuthProvider());
  }
  const title =
    mode === "reset"
      ? "Reset your password"
      : mode === "sign-up"
        ? "Create your account"
        : "Welcome back";

  async function submit() {
    if (busy) return;
    if (!email.trim()) {
      setMessage("Enter your email address.");
      return;
    }
    if (mode !== "reset" && !password) {
      setMessage("Enter your password.");
      return;
    }
    if (mode === "sign-up" && password !== confirm) {
      setMessage("Your passwords do not match.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      if (mode === "reset") {
        await sendPasswordResetEmail(auth, email.trim());
        setMessage(
          "If that address has an account, a reset email will arrive shortly.",
        );
      } else if (mode === "sign-up")
        await createUserWithEmailAndPassword(auth, email.trim(), password);
      else await signInWithEmailAndPassword(auth, email.trim(), password);
    } catch (error) {
      setMessage(authErrorMessage(error));
    } finally {
      setPassword("");
      setConfirm("");
      setBusy(false);
    }
  }
  function changeMode(next: typeof mode) {
    setMode(next);
    setMessage("");
    setPassword("");
    setConfirm("");
  }
  return (
    <View className="rounded-2xl border border-forest/20 bg-white p-6">
      <Text
        accessibilityRole="header"
        className="mb-5 text-2xl font-bold text-forest"
      >
        {title}
      </Text>
      {Platform.OS === "web" && mode !== "reset" && (
        <>
          <AccountButton
            secondary
            icon={<GoogleIcon />}
            title="Continue with Google"
            disabled={busy}
            onPress={signInWithGoogle}
          />
          <Text className="mb-5 text-center text-sm text-muted">or</Text>
        </>
      )}
      <Text className="mb-2 font-semibold text-forest">Email</Text>
      <TextInput
        accessibilityLabel="Email"
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType="email-address"
        autoComplete="email"
        value={email}
        onChangeText={setEmail}
        editable={!busy}
        className="mb-5 min-h-12 rounded-lg border border-forest/30 px-3 text-base text-forest"
      />
      {mode !== "reset" && (
        <>
          <Text className="mb-2 font-semibold text-forest">Password</Text>
          <TextInput
            accessibilityLabel="Password"
            secureTextEntry
            autoCapitalize="none"
            autoComplete={
              mode === "sign-up" ? "new-password" : "current-password"
            }
            value={password}
            onChangeText={setPassword}
            editable={!busy}
            onSubmitEditing={() => {
              if (mode === "sign-in") void submit();
            }}
            className="mb-5 min-h-12 rounded-lg border border-forest/30 px-3 text-base text-forest"
          />
        </>
      )}
      {mode === "sign-up" && (
        <>
          <Text className="mb-2 font-semibold text-forest">
            Confirm password
          </Text>
          <TextInput
            accessibilityLabel="Confirm password"
            secureTextEntry
            autoCapitalize="none"
            autoComplete="new-password"
            value={confirm}
            onChangeText={setConfirm}
            editable={!busy}
            className="mb-5 min-h-12 rounded-lg border border-forest/30 px-3 text-base text-forest"
          />
        </>
      )}
      <Text
        accessibilityLiveRegion="polite"
        className="my-2 text-base leading-6 text-forest"
      >
        {message}
      </Text>
      <AccountButton
        title={
          busy
            ? "Please wait…"
            : mode === "reset"
              ? "Send reset email"
              : mode === "sign-up"
                ? "Create account"
                : "Sign in"
        }
        disabled={busy}
        onPress={() => void submit()}
      />
      <AccountButton
        secondary
        title={mode === "sign-in" ? "Create an account" : "Back to sign in"}
        disabled={busy}
        onPress={() => changeMode(mode === "sign-in" ? "sign-up" : "sign-in")}
      />
      {mode === "sign-in" && (
        <AccountButton
          secondary
          title="Forgot your password?"
          disabled={busy}
          onPress={() => changeMode("reset")}
        />
      )}
    </View>
  );
}
