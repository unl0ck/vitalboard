import {
  Activity,
  Apple,
  BedDouble,
  Brain,
  Ear,
  Flame,
  Heart,
  type LucideIcon,
  PersonStanding,
} from "lucide-react";
import type { Category } from "./types";

export const CATEGORIES: Record<Category, { name: string; color: string; icon: LucideIcon }> = {
  activity: { name: "Bewegung", color: "var(--activity)", icon: Flame },
  heart: { name: "Herz", color: "var(--heart)", icon: Heart },
  sleep: { name: "Schlaf", color: "var(--sleep)", icon: BedDouble },
  body: { name: "Körper", color: "var(--body)", icon: PersonStanding },
  vitals: { name: "Vitalwerte", color: "var(--vitals)", icon: Activity },
  nutrition: { name: "Ernährung", color: "var(--nutrition)", icon: Apple },
  mind: { name: "Achtsamkeit", color: "var(--mind)", icon: Brain },
  hearing: { name: "Hören", color: "var(--hearing)", icon: Ear },
};
