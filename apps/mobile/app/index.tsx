import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Image, Platform, ScrollView, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useAuthState } from "@prayerpath/auth";
import { clientAuth } from "../src/lib/firebase";
import { AuthForm } from "../src/components/auth-form";
import { MemberAccount } from "../src/components/member-account";

export default function Home() {
  const [auth] = useState(clientAuth);
  const { user, ready } = useAuthState(auth);
  const queries = useQueryClient();
  useEffect(() => {
    queries.removeQueries({
      predicate: (query) => query.queryKey[0] !== user?.uid,
    });
  }, [queries, user?.uid]);
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: "#f8f5ee" }}>
      <ScrollView
        keyboardShouldPersistTaps="handled"
        contentContainerStyle={{ flexGrow: 1 }}
      >
        <View className="mx-auto w-full max-w-xl flex-1 px-6 pb-12 pt-10">
          <View className="flex-row items-center gap-3">
            <Image
              source={require("../public/icons/prayerpath-icon.png")}
              style={{ width: 48, height: 48 }}
              accessible={false}
            />
            <Text className="text-lg font-bold text-forest">PrayerPath</Text>
          </View>
          {!ready ? (
            <Text
              accessibilityLiveRegion="polite"
              className="my-12 text-base text-forest"
            >
              Restoring your session…
            </Text>
          ) : user && auth ? (
            <MemberAccount key={user.uid} user={user} auth={auth} />
          ) : (
            <>
              <View className="mb-8 mt-12">
                <Text className="mb-4 text-sm font-semibold uppercase tracking-widest text-muted">
                  A daily space for prayer
                </Text>
                <Text
                  accessibilityRole="header"
                  className="text-4xl font-bold leading-tight text-forest"
                >
                  Rooted in the Word. United in prayer.
                </Text>
                <Text className="mt-6 text-lg leading-7 text-muted">
                  A place to return to prayer, one day at a time.
                </Text>
              </View>
              {auth ? (
                <AuthForm auth={auth} />
              ) : (
                <View className="rounded-2xl border border-forest/20 bg-white p-6">
                  <Text className="text-xl font-semibold text-forest">
                    Your prayer space is taking shape.
                  </Text>
                  <Text className="mt-3 text-base leading-6 text-muted">
                    Sign-in is not configured yet. Please return once PrayerPath
                    is ready.
                  </Text>
                </View>
              )}
              {Platform.OS === "web" && (
                <View className="mt-8">
                  <Text className="text-lg font-semibold text-forest">
                    Keep it close
                  </Text>
                  <Text className="mt-3 text-base leading-6 text-muted">
                    On iPhone, open this site in Safari, tap Share, then Add to
                    Home Screen. On Android, choose Install app or Add to Home
                    screen in your browser menu.
                  </Text>
                  <Text className="mt-3 text-sm leading-5 text-muted">
                    An internet connection is needed. Offline prayer reading is
                    not available yet.
                  </Text>
                </View>
              )}
            </>
          )}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
