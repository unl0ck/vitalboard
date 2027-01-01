import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";
import { ApiError } from "./api/client";
import { router } from "./app/router";
import { applyTheme } from "./app/theme";
import "./app/theme.css";

/** Abgelaufene Sitzung: zur Anmeldung und danach zurück. */
function onError(error: Error) {
  const { pathname, search } = router.state.location;
  if (error instanceof ApiError && error.status === 401 && pathname !== "/anmelden") {
    if (pathname === "/einladung") return;
    queryClient.clear();
    void router.navigate(`/anmelden?weiter=${encodeURIComponent(pathname + search)}`);
  }
}

const queryClient = new QueryClient({
  queryCache: new QueryCache({ onError }),
  mutationCache: new MutationCache({ onError }),
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 2,
    },
  },
});

applyTheme();
createRoot(document.getElementById("root") as HTMLElement).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
