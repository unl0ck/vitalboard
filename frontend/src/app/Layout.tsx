import { Compass, Dumbbell, LayoutGrid, type LucideIcon, Upload, User, Users } from "lucide-react";
import { useEffect } from "react";
import { NavLink, Outlet, useLocation } from "react-router";
import { useMe } from "@/api/queries";
import { ErrorState, Skeleton } from "@/ui/states";

type Item = [string, string, LucideIcon];

const ITEMS: Item[] = [
  ["/", "Übersicht", LayoutGrid],
  ["/entdecken", "Entdecken", Compass],
  ["/trainings", "Trainings", Dumbbell],
  ["/daten", "Daten", Upload],
  ["/profil", "Profil", User],
];

export function Layout() {
  const me = useMe();
  const { pathname } = useLocation();
  useEffect(() => {
    if (pathname) window.scrollTo(0, 0);
  }, [pathname]);

  if (me.isPending) return <Skeleton className="m-4 h-40" />;
  if (me.isError) {
    return (
      <div className="p-4">
        <ErrorState error={me.error} retry={() => void me.refetch()} />
      </div>
    );
  }
  const side: Item[] = me.data.is_admin ? [...ITEMS, ["/nutzer", "Nutzer", Users]] : ITEMS;

  return (
    <div className="md:flex">
      <nav
        aria-label="Hauptmenü"
        className="fixed inset-x-0 bottom-0 z-10 border-line border-t bg-surface/85 pb-[env(safe-area-inset-bottom)] backdrop-blur md:sticky md:top-0 md:h-dvh md:w-56 md:shrink-0 md:border-t-0 md:border-r md:p-3"
      >
        <p className="hidden px-3 pt-2 pb-4 font-semibold text-[17px] md:block">Vitalboard</p>
        <ul className="flex md:flex-col md:gap-1">
          {side.map(([to, label, Icon]) => (
            <li
              key={to}
              // Unten ist nur Platz für fünf; die Nutzerverwaltung steht dann im Profil.
              className={to === "/nutzer" ? "hidden md:block" : "flex-1 md:flex-none"}
            >
              <NavLink
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex min-h-13 flex-col items-center justify-center gap-0.5 text-[11px] md:min-h-11 md:flex-row md:justify-start md:gap-3 md:rounded-xl md:px-3 md:text-[15px] ${isActive ? "font-semibold md:bg-grid" : "text-ink-2"}`
                }
              >
                <Icon size={20} aria-hidden />
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <main className="mx-auto w-full min-w-0 max-w-[1100px] space-y-5 p-4 pb-28 md:p-8">
        <Outlet />
      </main>
    </div>
  );
}
