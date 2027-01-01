import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api, unwrap } from "./client";
import type { components } from "./schema";

export type Range = components["schemas"]["TimeRange"];

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: () => unwrap(api.GET("/api/me")), retry: false });

export const useConfig = () =>
  useQuery({
    queryKey: ["config"],
    queryFn: () => unwrap(api.GET("/api/auth/config")),
    staleTime: Number.POSITIVE_INFINITY,
  });

export const useCatalog = () =>
  useQuery({
    queryKey: ["catalog"],
    queryFn: () => unwrap(api.GET("/api/metrics")),
    staleTime: Number.POSITIVE_INFINITY,
  });

export const useOverview = () =>
  useQuery({ queryKey: ["overview"], queryFn: () => unwrap(api.GET("/api/overview")) });

export const seriesQuery = (id: string, range: Range, end: string | undefined) => ({
  queryKey: ["series", id, range, end ?? "today"],
  queryFn: () =>
    unwrap(
      api.GET("/api/metrics/{metric_id}/series", {
        params: { path: { metric_id: id }, query: { range, end } },
      }),
    ),
  placeholderData: keepPreviousData,
});
