import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ChevronRight, Dumbbell } from "lucide-react";
import { Link, useParams } from "react-router";
import { api, type Schemas, unwrap } from "@/api/client";
import { LineChart } from "@/charts/charts";
import { Button } from "@/ui/Button";
import { Card, PageTitle, Section } from "@/ui/Card";
import * as format from "@/ui/format";
import { EmptyState, ErrorState, Skeleton } from "@/ui/states";
import { sportName } from "./sports";

type Workout = Schemas["WorkoutOut"];
const PAGE = 30;

const distance = (meters: number) => `${format.number(meters / 1000, 2)} km`;

function facts(w: Workout): [string, string][] {
  const rows: [string, string | null][] = [
    ["Dauer", format.hours(w.duration_s / 3600)],
    ["Strecke", w.distance_m === null ? null : distance(w.distance_m)],
    ["Energie", w.energy_kcal === null ? null : `${format.number(w.energy_kcal)} kcal`],
    ["Höhenmeter", w.elevation_m === null ? null : `${format.number(w.elevation_m)} m`],
    ["Schritte", w.steps === null ? null : format.number(w.steps)],
    ["Puls im Mittel", w.hr_avg === null ? null : `${format.number(w.hr_avg)} bpm`],
    ["Höchster Puls", w.hr_max === null ? null : `${format.number(w.hr_max)} bpm`],
    ["Niedrigster Puls", w.hr_min === null ? null : `${format.number(w.hr_min)} bpm`],
  ];
  return rows.filter((row): row is [string, string] => row[1] !== null);
}

export function Workouts() {
  const query = useInfiniteQuery({
    queryKey: ["workouts"],
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) =>
      unwrap(api.GET("/api/workouts", { params: { query: { before: pageParam, limit: PAGE } } })),
    getNextPageParam: (last) => (last.length === PAGE ? last.at(-1)?.start_at : undefined),
  });
  if (query.isError) {
    return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  }
  if (!query.data) return <Skeleton className="h-64" />;

  const months = new Map<string, Workout[]>();
  for (const workout of query.data.pages.flat()) {
    const key = format.monthYear(format.isoDay(new Date(workout.start_at)));
    months.set(key, [...(months.get(key) ?? []), workout]);
  }

  return (
    <>
      <PageTitle>Trainings</PageTitle>
      {!months.size && (
        <EmptyState title="Noch keine Trainings">
          <Link to="/daten" className="underline">
            Daten hochladen
          </Link>
        </EmptyState>
      )}
      {[...months].map(([month, workouts]) => (
        <Section key={month} title={month}>
          <Card>
            <ul className="divide-y divide-line">
              {workouts.map((w) => (
                <li key={w.id}>
                  <Link to={`/trainings/${w.id}`} className="flex min-h-14 items-center gap-3">
                    <Dumbbell size={18} aria-hidden style={{ color: "var(--activity)" }} />
                    <span className="flex-1">
                      <span className="block font-semibold">{w.title ?? sportName(w.sport)}</span>
                      <span className="text-[13px] text-ink-2">{format.dateTime(w.start_at)}</span>
                    </span>
                    <span className="text-right text-[13px]">
                      {format.hours(w.duration_s / 3600)}
                      {w.distance_m !== null && (
                        <span className="block text-ink-2">{distance(w.distance_m)}</span>
                      )}
                    </span>
                    <ChevronRight size={16} aria-hidden className="text-ink-2" />
                  </Link>
                </li>
              ))}
            </ul>
          </Card>
        </Section>
      ))}
      {query.hasNextPage && (
        <Button
          onClick={() => void query.fetchNextPage()}
          disabled={query.isFetchingNextPage}
          className="w-full"
        >
          Ältere anzeigen
        </Button>
      )}
    </>
  );
}

function HeartRate({ samples }: { samples: unknown[] }) {
  const points = samples as [string, number][];
  const start = points[0] ? Date.parse(points[0][0]) : 0;
  const slots = points.map(([time]) => {
    const minute = Math.round((Date.parse(time) - start) / 60000);
    return { key: time, label: `${minute}`, title: `Minute ${minute}` };
  });
  return (
    <Section title="Pulsverlauf">
      <Card>
        <LineChart
          slots={slots}
          label="Puls während des Trainings"
          format={(v) => format.number(v)}
          values={points.map(([, bpm]) => `${format.number(bpm)} bpm`)}
          series={[{ name: "Puls", color: "var(--heart)", data: points.map(([, bpm]) => bpm) }]}
        />
      </Card>
    </Section>
  );
}

export function WorkoutPage() {
  const { id = "" } = useParams();
  const query = useQuery({
    queryKey: ["workout", id],
    queryFn: () =>
      unwrap(api.GET("/api/workouts/{workout_id}", { params: { path: { workout_id: id } } })),
  });
  if (query.isError) {
    return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  }
  if (!query.data) return <Skeleton className="h-64" />;
  const workout = query.data;
  return (
    <>
      <PageTitle>{workout.title ?? sportName(workout.sport)}</PageTitle>
      <p className="text-ink-2">{format.dateTime(workout.start_at)}</p>
      <Card>
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {facts(workout).map(([label, value]) => (
            <div key={label}>
              <dt className="text-[13px] text-ink-2">{label}</dt>
              <dd className="font-semibold text-[22px]">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>
      {workout.heart_rate?.length ? <HeartRate samples={workout.heart_rate} /> : null}
    </>
  );
}
