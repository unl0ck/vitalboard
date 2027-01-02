import { createBrowserRouter, Link } from "react-router";
import { Invite, Login } from "@/features/auth";
import { Authorize } from "@/features/authorize";
import { Data } from "@/features/data";
import { Discover } from "@/features/discover";
import { MetricPage } from "@/features/metric";
import { Overview } from "@/features/overview";
import { Profile } from "@/features/profile";
import { Users } from "@/features/users";
import { WorkoutPage, Workouts } from "@/features/workouts";
import { EmptyState } from "@/ui/states";
import { Layout } from "./Layout";

function NotFound() {
  return (
    <EmptyState title="Diese Seite gibt es nicht">
      <Link to="/" className="underline">
        Zur Übersicht
      </Link>
    </EmptyState>
  );
}

export const router = createBrowserRouter([
  { path: "/anmelden", element: <Login /> },
  { path: "/einladung", element: <Invite /> },
  { path: "/app-login/authorize", element: <Authorize /> },
  {
    element: <Layout />,
    children: [
      { index: true, element: <Overview /> },
      { path: "entdecken", element: <Discover /> },
      { path: "entdecken/:category", element: <Discover /> },
      { path: "messwerte/:id", element: <MetricPage /> },
      { path: "trainings", element: <Workouts /> },
      { path: "trainings/:id", element: <WorkoutPage /> },
      { path: "daten", element: <Data /> },
      { path: "profil", element: <Profile /> },
      { path: "nutzer", element: <Users /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);
