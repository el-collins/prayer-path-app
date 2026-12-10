import { useState } from "react";
import { Text, View } from "react-native";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import type {
  DayDetail,
  Programme,
  ProgrammeClient,
} from "@prayerpath/api-client/programmes";
import { AccountButton } from "./account-button";

export function ProgrammeReader({
  api,
  uid,
  programme,
  number,
  navigate,
  back,
}: {
  api: ProgrammeClient;
  uid: string;
  programme: Programme;
  number: number;
  navigate: (day: number) => void;
  back: () => void;
}) {
  const queries = useQueryClient();
  const key = [uid, "programme-day", programme.id, number];
  const detail = useQuery({
    queryKey: key,
    queryFn: () => api.day(programme.id, number),
    retry: false,
  });
  const [position, setPosition] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [showOriginal, setShowOriginal] = useState(false);
  const prayer = detail.data?.prayers[position];
  async function complete() {
    setBusy(true);
    setMessage("");
    try {
      const day = await api.complete(
        programme.id,
        number,
        !detail.data?.day.completed_at,
      );
      queries.setQueryData<DayDetail>(key, (previous) =>
        previous ? { ...previous, day } : previous,
      );
      await queries.invalidateQueries({
        queryKey: [uid, "programme", programme.id],
      });
      setMessage(
        day.completed_at ? "Day marked complete." : "Completion undone.",
      );
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Unable to update completion.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <View className="my-6 rounded-2xl bg-white p-5">
      <Text className="text-base text-muted">{programme.name}</Text>
      <Text
        accessibilityRole="header"
        className="my-3 text-2xl font-bold text-forest"
      >
        Day {number} of {programme.total_days}
      </Text>
      {detail.isPending && (
        <Text className="text-muted">Loading your prayers…</Text>
      )}
      {detail.isError && (
        <>
          <Text className="text-forest">{detail.error.message}</Text>
          <AccountButton
            title="Retry day"
            onPress={() => void detail.refetch()}
          />
        </>
      )}
      {prayer && (
        <>
          <Text className="mb-4 font-semibold text-muted">
            Prayer {position + 1} of {detail.data?.prayers.length} ·{" "}
            {prayer.content_type === "ai_generated"
              ? "AI-generated"
              : "Original source"}
          </Text>
          <Text selectable className="text-xl leading-8 text-forest">
            {prayer.text_snapshot}
          </Text>
          {prayer.scripture_references.map((reference, index) => (
            <Text
              key={`${index}:${reference}`}
              className="mt-4 text-lg font-semibold text-forest"
            >
              {reference}
            </Text>
          ))}
          <Text className="mt-6 text-base text-muted">
            {prayer.content_type === "ai_generated" ? "Inspired by" : "Source"}
            : {prayer.source_guide_title} · {prayer.source_document_title},
            page {prayer.source_page}
          </Text>
          {prayer.category_name && (
            <Text className="mt-2 text-muted">
              Category: {prayer.category_name}
            </Text>
          )}
          {prayer.content_type !== "ai_generated" &&
            prayer.text_snapshot !== prayer.original_source_text && (
              <>
                <AccountButton
                  secondary
                  title={
                    showOriginal
                      ? "Hide original extraction"
                      : "View original extraction"
                  }
                  onPress={() => setShowOriginal(!showOriginal)}
                />
                {showOriginal && (
                  <Text selectable className="text-base leading-7 text-muted">
                    {prayer.original_source_text}
                  </Text>
                )}
              </>
            )}
          <AccountButton
            secondary
            title="Previous prayer"
            disabled={position === 0 || busy}
            onPress={() => {
              setPosition(position - 1);
              setShowOriginal(false);
            }}
          />
          <AccountButton
            title="Next prayer"
            disabled={
              position + 1 >= (detail.data?.prayers.length ?? 0) || busy
            }
            onPress={() => {
              setPosition(position + 1);
              setShowOriginal(false);
            }}
          />
          <Text className="my-2 font-semibold text-forest">
            {detail.data?.day.completed_at
              ? "Day completed"
              : "Day not completed"}
          </Text>
          <AccountButton
            title={
              busy
                ? "Saving…"
                : detail.data?.day.completed_at
                  ? "Undo day completion"
                  : "Mark day complete"
            }
            disabled={busy || detail.data?.day.generation_status !== "ready"}
            onPress={() => void complete()}
          />
        </>
      )}
      <Text accessibilityLiveRegion="polite" className="my-3 text-forest">
        {message}
      </Text>
      <AccountButton
        secondary
        title="Previous day"
        disabled={number === 1 || busy}
        onPress={() => navigate(number - 1)}
      />
      <AccountButton
        secondary
        title="Next day"
        disabled={number >= programme.total_days || busy}
        onPress={() => navigate(number + 1)}
      />
      <AccountButton
        secondary
        title="Programme overview"
        disabled={busy}
        onPress={back}
      />
    </View>
  );
}
