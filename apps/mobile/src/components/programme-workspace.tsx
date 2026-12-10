import { useMemo, useState } from "react";
import { Text, View } from "react-native";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createProgrammeClient } from "@prayerpath/api-client/programmes";
import type { User } from "@prayerpath/auth";
import { AccountButton } from "./account-button";
import { ProgrammeCreate } from "./programme-create";
import { ProgrammeReader } from "./programme-reader";

export function ProgrammeWorkspace({ user }: { user: User }) {
  const api = useMemo(
    () =>
      createProgrammeClient(
        process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1",
        () => user.getIdToken(),
      ),
    [user],
  );
  const queries = useQueryClient();
  const [creating, setCreating] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [day, setDay] = useState<number | null>(null);
  const [page, setPage] = useState(0);
  const [batchBusy, setBatchBusy] = useState(false);
  const [batchMessage, setBatchMessage] = useState("");
  const list = useQuery({
    queryKey: [user.uid, "programmes", page],
    queryFn: () => api.list(page * 20),
    enabled: !creating && !selected,
    retry: false,
  });
  const overview = useQuery({
    queryKey: [user.uid, "programme", selected],
    queryFn: () => api.overview(selected!),
    enabled: Boolean(selected),
    retry: false,
  });
  async function queueNextBatch() {
    if (!selected) return;
    setBatchBusy(true);
    setBatchMessage("");
    try {
      await api.queueNextBatch(selected);
      await overview.refetch();
      setBatchMessage("Generating the next days…");
    } catch (error) {
      setBatchMessage(
        error instanceof Error ? error.message : "Unable to queue the next days.",
      );
    } finally {
      setBatchBusy(false);
    }
  }
  async function retryBatch(batchId: string) {
    if (!selected) return;
    setBatchBusy(true);
    setBatchMessage("");
    try {
      await api.retryBatch(selected, batchId);
      await overview.refetch();
      setBatchMessage("Retrying generation…");
    } catch (error) {
      setBatchMessage(
        error instanceof Error ? error.message : "Unable to retry generation.",
      );
    } finally {
      setBatchBusy(false);
    }
  }
  if (creating)
    return (
      <ProgrammeCreate
        api={api}
        uid={user.uid}
        cancel={() => setCreating(false)}
        created={(id) => {
          void queries.invalidateQueries({
            queryKey: [user.uid, "programmes"],
          });
          setSelected(id);
          setCreating(false);
        }}
      />
    );
  if (selected && overview.data && day !== null)
    return (
      <ProgrammeReader
        key={`${selected}:${day}`}
        api={api}
        uid={user.uid}
        programme={overview.data.programme}
        number={day}
        navigate={setDay}
        back={() => setDay(null)}
      />
    );
  if (selected)
    return (
      <View className="my-6 rounded-2xl border border-forest/20 p-5">
        {overview.isPending && (
          <Text className="text-muted">Loading your programme…</Text>
        )}
        {overview.isError && (
          <>
            <Text className="text-forest">{overview.error.message}</Text>
            <AccountButton
              title="Retry programme"
              onPress={() => void overview.refetch()}
            />
          </>
        )}
        {overview.data && (
          <>
            <Text
              accessibilityRole="header"
              className="text-2xl font-bold text-forest"
            >
              {overview.data.programme.name}
            </Text>
            <Text className="my-4 text-base text-muted">
              {overview.data.programme.total_days} days ·{" "}
              {overview.data.programme.prayers_per_day} prayers per day ·{" "}
              {overview.data.programme.distribution_strategy} arrangement
            </Text>
            <Text className="mb-4 text-lg font-semibold text-forest">
              {overview.data.completed_days} of{" "}
              {overview.data.programme.total_days} days completed (
              {Math.round(
                (overview.data.completed_days /
                  overview.data.programme.total_days) *
                  100,
              )}
              %)
            </Text>
            <Text className="mb-4 text-muted">
              {overview.data.ready_days} ready · {overview.data.pending_days}{" "}
              waiting · {overview.data.generating_days} generating ·{" "}
              {overview.data.failed_days} failed
            </Text>
            {overview.data.active_batch?.status === "failed" && (
              <>
                <Text className="text-forest">
                  Days {overview.data.active_batch.start_day}–
                  {overview.data.active_batch.end_day}:{" "}
                  {overview.data.active_batch.error_message ??
                    "Generation failed."}
                </Text>
                <AccountButton
                  title={batchBusy ? "Retrying…" : "Retry generation"}
                  disabled={batchBusy}
                  onPress={() => void retryBatch(overview.data!.active_batch!.id)}
                />
              </>
            )}
            {overview.data.active_batch &&
              overview.data.active_batch.status !== "failed" && (
                <Text className="text-muted">
                  Generating days {overview.data.active_batch.start_day}–
                  {overview.data.active_batch.end_day}…
                </Text>
              )}
            {overview.data.can_queue_next && (
              <AccountButton
                secondary
                title={batchBusy ? "Queuing…" : "Generate next days"}
                disabled={batchBusy}
                onPress={() => void queueNextBatch()}
              />
            )}
            {Boolean(batchMessage) && (
              <Text accessibilityLiveRegion="polite" className="my-2 text-forest">
                {batchMessage}
              </Text>
            )}
            <AccountButton
              title={
                overview.data.completed_days ===
                overview.data.programme.total_days
                  ? "Read again"
                  : "Continue praying"
              }
              onPress={() =>
                setDay(
                  overview.data!.days.find(
                    (item) =>
                      !item.completed_at && item.generation_status === "ready",
                  )?.day_number ?? 1,
                )
              }
            />
            {overview.data.days.map((item) => (
              <AccountButton
                key={item.id}
                secondary
                title={
                  item.generation_status === "failed" && item.error_message
                    ? `Day ${item.day_number} · failed · ${item.error_message}`
                    : `Day ${item.day_number} · ${item.generation_status} · ${item.completed_at ? "completed" : "not completed"}`
                }
                disabled={item.generation_status !== "ready"}
                onPress={() => setDay(item.day_number)}
              />
            ))}
          </>
        )}
        <AccountButton
          secondary
          title="My programmes"
          onPress={() => {
            setSelected(null);
            setDay(null);
          }}
        />
      </View>
    );
  return (
    <View className="my-6">
      <Text
        accessibilityRole="header"
        className="text-2xl font-bold text-forest"
      >
        My prayer programmes
      </Text>
      <AccountButton
        title="Create programme"
        onPress={() => setCreating(true)}
      />
      {list.isPending && (
        <Text className="my-4 text-muted">Loading programmes…</Text>
      )}
      {list.isError && (
        <>
          <Text className="text-forest">{list.error.message}</Text>
          <AccountButton
            title="Retry programmes"
            secondary
            onPress={() => void list.refetch()}
          />
        </>
      )}
      {list.data?.length === 0 && (
        <Text className="my-4 text-base text-muted">
          {page === 0
            ? "Create your first programme from approved prayers in the published library."
            : "No more programmes on this page."}
        </Text>
      )}
      {list.data?.map((item) => (
        <View key={item.id} className="my-3 rounded-xl bg-white p-4">
          <Text className="text-xl font-semibold text-forest">{item.name}</Text>
          <Text className="my-2 text-muted">
            {item.total_days} days · {item.prayers_per_day} prayers per day
          </Text>
          <AccountButton
            secondary
            title={`Open ${item.name}`}
            onPress={() => setSelected(item.id)}
          />
        </View>
      ))}
      {page > 0 && (
        <AccountButton
          secondary
          title="Previous programmes"
          onPress={() => setPage(page - 1)}
        />
      )}
      {list.data?.length === 20 && (
        <AccountButton
          secondary
          title="More programmes"
          onPress={() => setPage(page + 1)}
        />
      )}
    </View>
  );
}
