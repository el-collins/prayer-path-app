import { useMemo, useState } from "react";
import { Text, TextInput, View } from "react-native";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createAccountClient,
  type UserProfile,
} from "@prayerpath/api-client/accounts";
import {
  authErrorMessage,
  sendEmailVerification,
  signOut,
  type Auth,
  type User,
} from "@prayerpath/auth";
import { AccountButton } from "./account-button";
import { ProgrammeWorkspace } from "./programme-workspace";

function ProfileEditor({
  profile,
  save,
}: {
  profile: UserProfile;
  save: (name: string) => Promise<unknown>;
}) {
  const [name, setName] = useState(profile.display_name);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  return (
    <View className="my-5 rounded-2xl border border-forest/20 bg-white p-6">
      <Text
        accessibilityRole="header"
        className="mb-4 text-xl font-bold text-forest"
      >
        Your profile
      </Text>
      <Text className="mb-4 text-base text-muted">{profile.email}</Text>
      <Text className="mb-2 font-semibold text-forest">Display name</Text>
      <TextInput
        accessibilityLabel="Display name"
        autoComplete="name"
        maxLength={100}
        value={name}
        onChangeText={setName}
        editable={!busy}
        className="min-h-12 rounded-lg border border-forest/30 px-3 text-base text-forest"
      />
      <AccountButton
        title={busy ? "Saving…" : "Save profile"}
        disabled={busy || !name.trim()}
        onPress={async () => {
          setBusy(true);
          setMessage("");
          try {
            await save(name);
            setMessage("Profile saved.");
          } catch (error) {
            setMessage(
              error instanceof Error
                ? error.message
                : "Unable to save your profile.",
            );
          } finally {
            setBusy(false);
          }
        }}
      />
      <Text accessibilityLiveRegion="polite" className="text-base text-forest">
        {message}
      </Text>
    </View>
  );
}

export function MemberAccount({ user, auth }: { user: User; auth: Auth }) {
  const queries = useQueryClient();
  const api = useMemo(
    () =>
      createAccountClient(
        process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1",
        () => user.getIdToken(),
      ),
    [user],
  );
  const me = useQuery({
    queryKey: [user.uid, "me"],
    queryFn: () => api.me(),
    retry: false,
  });
  const categories = useQuery({
    queryKey: [user.uid, "categories"],
    queryFn: () => api.categories(),
    enabled: me.isSuccess,
    retry: false,
  });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function verifyEmail(refresh: boolean) {
    setBusy(true);
    setMessage("");
    try {
      if (refresh) {
        await user.reload();
        await user.getIdToken(true);
        const result = await me.refetch();
        if (result.error) throw result.error;
        setMessage(
          result.data?.email_verified
            ? "Your email is verified."
            : "Your email has not been verified yet. Follow the link in your email, then try again.",
        );
      } else {
        await sendEmailVerification(user);
        setMessage(
          "Verification email sent. Follow its link, then tap Check verification.",
        );
      }
    } catch (error) {
      setMessage(authErrorMessage(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <View className="mt-10">
      <Text
        accessibilityRole="header"
        className="text-3xl font-bold text-forest"
      >
        Welcome
        {me.data?.display_name ? `, ${me.data.display_name}` : " to PrayerPath"}
        .
      </Text>
      {me.isPending && (
        <Text
          accessibilityLiveRegion="polite"
          className="my-6 text-base text-muted"
        >
          Loading your account…
        </Text>
      )}
      {me.isError && (
        <View className="my-6">
          <Text
            accessibilityLiveRegion="polite"
            className="text-base text-forest"
          >
            {me.error.message}
          </Text>
          <AccountButton
            secondary
            title="Retry account"
            onPress={() => void me.refetch()}
          />
        </View>
      )}
      {me.data && (
        <>
          <ProgrammeWorkspace user={user} />
          <ProfileEditor
            profile={me.data}
            save={async (name) => {
              const profile = await api.updateProfile(name);
              queries.setQueryData([user.uid, "me"], profile);
            }}
          />
          {!me.data.email_verified && (
            <View className="mb-6 rounded-2xl border border-forest/20 p-5">
              <Text className="text-base leading-6 text-forest">
                Your email is not verified yet.
              </Text>
              <AccountButton
                secondary
                title="Send verification email"
                disabled={busy}
                onPress={() => void verifyEmail(false)}
              />
              <AccountButton
                secondary
                title="Check verification"
                disabled={busy}
                onPress={() => void verifyEmail(true)}
              />
            </View>
          )}
          <Text
            accessibilityRole="header"
            className="mb-3 text-xl font-bold text-forest"
          >
            Prayer categories
          </Text>
          <Text className="mb-4 text-base leading-6 text-muted">
            Explore the prayer categories used by the source library.
          </Text>
          {categories.isPending && (
            <Text className="text-muted">Loading categories…</Text>
          )}
          {categories.isError && (
            <>
              <Text className="text-forest">{categories.error.message}</Text>
              <AccountButton
                secondary
                title="Retry categories"
                onPress={() => void categories.refetch()}
              />
            </>
          )}
          {categories.data?.length === 0 && (
            <Text className="text-muted">
              No prayer categories are available yet.
            </Text>
          )}
          {categories.data?.map((category) => (
            <View key={category.id} className="mb-3 rounded-xl bg-white p-4">
              <Text className="text-base font-semibold text-forest">
                {category.name}
              </Text>
              {category.description && (
                <Text className="mt-2 text-muted">{category.description}</Text>
              )}
            </View>
          ))}
        </>
      )}
      <Text
        accessibilityLiveRegion="polite"
        className="my-3 text-base leading-6 text-forest"
      >
        {message}
      </Text>
      <AccountButton
        secondary
        title={busy ? "Please wait…" : "Sign out"}
        disabled={busy}
        onPress={async () => {
          setBusy(true);
          try {
            await signOut(auth);
            queries.clear();
          } catch (error) {
            setMessage(authErrorMessage(error));
            setBusy(false);
          }
        }}
      />
    </View>
  );
}
