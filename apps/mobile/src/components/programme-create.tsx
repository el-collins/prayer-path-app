import { useRef, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { useQuery } from "@tanstack/react-query";
import type {
  ProgrammeClient,
  PublishedGuide,
} from "@prayerpath/api-client/programmes";
import { AccountButton } from "./account-button";

const newRequest = () =>
  `programme_${Date.now()}_${Math.random().toString(36).slice(2)}`;
export function ProgrammeCreate({
  api,
  uid,
  created,
  cancel,
}: {
  api: ProgrammeClient;
  uid: string;
  created: (id: string) => void;
  cancel: () => void;
}) {
  const [name, setName] = useState("");
  const [days, setDays] = useState("5");
  const [prayers, setPrayers] = useState("5");
  const [strategy, setStrategy] = useState<"random" | "balanced">("balanced");
  const [mode, setMode] = useState<"original" | "ai_assisted" | "hybrid">(
    "original",
  );
  const [topic, setTopic] = useState("");
  const [selected, setSelected] = useState<Record<string, PublishedGuide>>({});
  const [page, setPage] = useState(0);
  const [review, setReview] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const requestId = useRef(newRequest());
  const guides = useQuery({
    queryKey: [uid, "published-guides", page],
    queryFn: () => api.guides(page * 20),
    retry: false,
  });
  const limits = useQuery({
    queryKey: [uid, "programme-limits"],
    queryFn: api.limits,
    retry: false,
  });
  function changed() {
    requestId.current = newRequest();
    setError("");
    setReview(false);
  }
  const count = Number(days) * Number(prayers);
  const available = Object.values(selected).reduce(
    (total, guide) => total + guide.approved_point_count,
    0,
  );
  const valid =
    name.trim() &&
    Number.isInteger(Number(days)) &&
    Number(days) > 0 &&
    Number(days) <= (limits.data?.max_days ?? 0) &&
    Number.isInteger(Number(prayers)) &&
    Number(prayers) > 0 &&
    Number(prayers) <= (limits.data?.max_prayers_per_day ?? 0) &&
    Object.keys(selected).length > 0;
  async function create() {
    setBusy(true);
    setError("");
    try {
      const programme = await api.create({
        request_id: requestId.current,
        name: name.trim(),
        total_days: Number(days),
        prayers_per_day: Number(prayers),
        guide_ids: Object.keys(selected),
        distribution_strategy: strategy,
        generation_mode: mode,
        ...(mode !== "original" && topic.trim() ? { topic: topic.trim() } : {}),
      });
      created(programme.id);
    } catch (error) {
      setError(
        error instanceof Error ? error.message : "Unable to create programme.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <View className="my-6 rounded-2xl border border-forest/20 bg-white p-5">
      <Text
        accessibilityRole="header"
        className="mb-4 text-2xl font-bold text-forest"
      >
        {review ? "Review your programme" : "Create a programme"}
      </Text>
      <Text className="mb-4 text-base text-muted">
        {mode === "original"
          ? "Original compilation uses approved prayers and preserves their wording. No AI generation is used."
          : mode === "ai_assisted"
            ? "AI-assisted writes new prayer points inspired by your selected guides. Generated items are clearly labeled and never presented as exact quotations."
            : "Hybrid mixes unchanged approved prayers with new AI-written ones. Each item is labeled with its actual type."}
      </Text>
      {review ? (
        <>
          <Text className="text-xl font-semibold text-forest">
            {name.trim()}
          </Text>
          <Text className="my-3 text-base text-forest">
            {days} days × {prayers} prayers = {count} prayers. Arrangement:{" "}
            {strategy}. Generation: {mode}
            {mode !== "original" && topic.trim() ? ` · Topic: ${topic.trim()}` : ""}.
          </Text>
          {Object.values(selected).map((guide) => (
            <Text key={guide.id} className="mb-2 text-base text-forest">
              • {guide.title}
            </Text>
          ))}
          <Text className="my-3 text-base text-muted">
            All days will be ready when created. Reopening them will not
            reshuffle the prayers.
          </Text>
          <AccountButton
            title={busy ? "Creating…" : "Create programme"}
            disabled={busy}
            onPress={() => void create()}
          />
          <AccountButton
            title="Edit settings"
            secondary
            disabled={busy}
            onPress={() => setReview(false)}
          />
        </>
      ) : (
        <>
          <Text className="font-semibold text-forest">Programme name</Text>
          <TextInput
            accessibilityLabel="Programme name"
            value={name}
            maxLength={150}
            onChangeText={(value) => {
              setName(value);
              changed();
            }}
            className="my-2 min-h-12 rounded border border-forest/30 px-3 text-base text-forest"
          />
          <Text className="font-semibold text-forest">
            Days (1–{limits.data?.max_days ?? "…"})
          </Text>
          <TextInput
            accessibilityLabel="Number of days"
            keyboardType="number-pad"
            value={days}
            maxLength={2}
            onChangeText={(value) => {
              setDays(value);
              changed();
            }}
            className="my-2 min-h-12 rounded border border-forest/30 px-3 text-base text-forest"
          />
          <Text className="font-semibold text-forest">
            Prayers per day (1–{limits.data?.max_prayers_per_day ?? "…"})
          </Text>
          <TextInput
            accessibilityLabel="Prayers per day"
            keyboardType="number-pad"
            value={prayers}
            maxLength={2}
            onChangeText={(value) => {
              setPrayers(value);
              changed();
            }}
            className="my-2 min-h-12 rounded border border-forest/30 px-3 text-base text-forest"
          />
          <Text className="mt-4 font-semibold text-forest">Arrangement</Text>
          {(["balanced", "random"] as const).map((value) => (
            <AccountButton
              key={value}
              secondary={strategy !== value}
              title={`${strategy === value ? "Selected: " : ""}${value === "balanced" ? "Balanced across guides and categories" : "Random mix"}`}
              onPress={() => {
                setStrategy(value);
                changed();
              }}
            />
          ))}
          <Text className="mt-4 font-semibold text-forest">
            Generation mode
          </Text>
          {(["original", "ai_assisted", "hybrid"] as const).map((value) => (
            <AccountButton
              key={value}
              secondary={mode !== value}
              disabled={value !== "original" && !limits.data?.ai_generation_available}
              title={`${mode === value ? "Selected: " : ""}${
                value === "original"
                  ? "Original compilation"
                  : value === "ai_assisted"
                    ? "AI-assisted"
                    : "Hybrid"
              }${value !== "original" && !limits.data?.ai_generation_available ? " (unavailable)" : ""}`}
              onPress={() => {
                setMode(value);
                changed();
              }}
            />
          ))}
          {mode !== "original" && (
            <>
              <Text className="mt-2 font-semibold text-forest">
                Topic (optional)
              </Text>
              <TextInput
                accessibilityLabel="Topic"
                value={topic}
                maxLength={200}
                onChangeText={(value) => {
                  setTopic(value);
                  changed();
                }}
                className="my-2 min-h-12 rounded border border-forest/30 px-3 text-base text-forest"
              />
            </>
          )}
          <Text className="my-3 font-semibold text-forest">
            Choose published guides (up to 20)
          </Text>
          {guides.isPending && (
            <Text className="text-muted">Loading guides…</Text>
          )}
          {guides.data?.length === 0 && (
            <Text className="text-muted">
              No published guides on this page. Approved content must be
              published by an administrator first.
            </Text>
          )}
          {guides.data?.map((guide) => (
            <Pressable
              key={guide.id}
              accessibilityRole="checkbox"
              accessibilityState={{ checked: Boolean(selected[guide.id]) }}
              onPress={() => {
                if (!selected[guide.id] && Object.keys(selected).length >= 20) {
                  setError("Choose at most 20 guides.");
                  return;
                }
                setSelected((previous) => {
                  const next = { ...previous };
                  if (next[guide.id]) delete next[guide.id];
                  else next[guide.id] = guide;
                  return next;
                });
                changed();
              }}
              className="my-2 rounded-xl border border-forest/25 p-4"
            >
              <Text className="text-base font-semibold text-forest">
                {selected[guide.id] ? "Selected · " : ""}
                {guide.title}
              </Text>
              <Text className="mt-1 text-muted">
                {guide.approved_point_count} approved prayers
              </Text>
            </Pressable>
          ))}
          {page > 0 && (
            <AccountButton
              secondary
              title="Previous guides"
              onPress={() => setPage(page - 1)}
            />
          )}
          {guides.data?.length === 20 && (
            <AccountButton
              secondary
              title="More guides"
              onPress={() => setPage(page + 1)}
            />
          )}
          <Text className="my-3 text-base text-muted">
            {Object.keys(selected).length} guides selected · {available}{" "}
            available prayers before duplicate checks.{" "}
            {available < count
              ? `You need ${count} prayers; select more guides or reduce the size.`
              : "Duplicate source passages are excluded. Balance depends on available content."}
          </Text>
          <AccountButton
            title="Review programme"
            disabled={!valid || available < count}
            onPress={() => setReview(true)}
          />
        </>
      )}
      {(guides.isError || limits.isError) && (
        <AccountButton
          title="Retry loading guides and limits"
          secondary
          onPress={() => {
            void guides.refetch();
            void limits.refetch();
          }}
        />
      )}
      <Text
        accessibilityLiveRegion="polite"
        className="my-2 text-base text-forest"
      >
        {error || guides.error?.message || limits.error?.message}
      </Text>
      <AccountButton
        secondary
        title="Back to my programmes"
        disabled={busy}
        onPress={cancel}
      />
    </View>
  );
}
