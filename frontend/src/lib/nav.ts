import {
  FileText,
  FolderClosed,
  LayoutGrid,
  Layers3,
  Package,
  Settings2,
  ShieldCheck,
  Upload,
  Users,
  type LucideIcon,
} from "lucide-react";

import { t } from "@/lib/i18n";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

export const NAV: NavGroup[] = [
  {
    label: t.nav.groupAnalysis,
    items: [
      { href: "/clients", label: t.nav.clients, icon: FolderClosed },
      { href: "/", label: t.nav.dashboard, icon: LayoutGrid },
      { href: "/customers", label: t.nav.customers, icon: Users },
      { href: "/products", label: t.nav.products, icon: Package },
      { href: "/analysis", label: t.nav.analysis, icon: Layers3 },
      { href: "/reports", label: t.nav.reports, icon: FileText },
    ],
  },
  {
    label: t.nav.groupData,
    items: [
      { href: "/import", label: t.nav.import, icon: Upload },
      { href: "/quality", label: t.nav.quality, icon: ShieldCheck },
    ],
  },
  {
    label: t.nav.groupSystem,
    items: [{ href: "/settings", label: t.nav.settings, icon: Settings2 }],
  },
];

export function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}
