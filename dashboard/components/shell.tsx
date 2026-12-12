"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  FileText,
  FlaskConical,
  LayoutDashboard,
  Menu,
  Plus,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { proxyGet } from "@/lib/client";
import type { Health } from "@/lib/types";
import { cn } from "@/lib/utils";

const nav = [
  { href: "/", label: "Overview", icon: LayoutDashboard, exact: true },
  { href: "/research", label: "Investigaciones", icon: Search, exact: true },
  { href: "/research/new", label: "Nueva investigación", icon: Plus, exact: true },
  { href: "/documents", label: "Documentos", icon: FileText },
  { href: "/evals", label: "Evaluaciones", icon: FlaskConical },
  { href: "/system", label: "Sistema", icon: Activity },
];

const titles: Array<[RegExp, string]> = [
  [/^\/research\/new/, "Nueva investigación"],
  [/^\/research\/[^/]+/, "Detalle de investigación"],
  [/^\/research/, "Investigaciones"],
  [/^\/documents/, "Documentos"],
  [/^\/evals/, "Evaluaciones"],
  [/^\/system/, "Sistema"],
  [/^\/$/, "Overview"],
];

function SidebarBody({ pathname }: { pathname: string }) {
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-5 py-6">
        <span className="grid h-9 w-9 place-items-center rounded-xl border border-verified/30 bg-verified/10">
          <ShieldCheck className="h-5 w-5 text-verified" />
        </span>
        <div>
          <p className="text-sm font-semibold tracking-tight text-ink">CiteGuard</p>
          <p className="text-[11px] uppercase tracking-[0.18em] text-faint">Evidence Console</p>
        </div>
      </div>

      <div className="mx-5 mb-4 h-px bg-line" />

      <nav className="flex-1 space-y-1 px-3">
        {nav.map((item) => {
          const active = item.exact
            ? pathname === item.href
            : pathname === item.href || pathname.startsWith(`${item.href}/`);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition",
                active
                  ? "bg-elevated text-ink shadow-[inset_2px_0_0_0_var(--color-verified)]"
                  : "text-muted hover:bg-elevated/60 hover:text-ink",
              )}
            >
              <Icon className={cn("h-4 w-4", active ? "text-verified" : "text-faint")} />
              {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="space-y-3 p-5">
        <div className="rounded-xl border border-line bg-surface p-3">
          <p className="text-[11px] uppercase tracking-[0.16em] text-faint">Entorno</p>
          <div className="mt-2 flex items-center justify-between">
            <span className="text-xs text-muted">AegisCloud · demo</span>
            <span className="flex items-center gap-1.5 text-[11px] text-verified">
              <span className="pulse-dot h-1.5 w-1.5 rounded-full bg-verified" />
              live
            </span>
          </div>
        </div>
        <p className="font-mono text-[10px] leading-4 text-faint">
          citeguard v1.0
          <br />
          synthetic corpus · 18 docs
        </p>
      </div>
    </div>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: () => proxyGet<Health>("/health"),
    refetchInterval: 30_000,
  });
  const title = titles.find(([pattern]) => pattern.test(pathname))?.[1] ?? "CiteGuard";

  const healthTone = !health
    ? "bg-faint"
    : health.status === "ok"
      ? "bg-verified"
      : "bg-partial";

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[248px_1fr]">
      <aside className="sticky top-0 hidden h-screen border-r border-line bg-surface/60 backdrop-blur-xl lg:block">
        <SidebarBody pathname={pathname} />
      </aside>

      {open ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            className="absolute inset-0 bg-black/70"
            aria-label="Cerrar menú"
            onClick={() => setOpen(false)}
          />
          <aside className="animate-fade absolute left-0 top-0 h-full w-[280px] border-r border-line bg-surface">
            <button
              className="absolute right-3 top-3 rounded-md p-2 text-muted hover:text-ink"
              onClick={() => setOpen(false)}
              aria-label="Cerrar menú"
            >
              <X className="h-4 w-4" />
            </button>
            <SidebarBody pathname={pathname} />
          </aside>
        </div>
      ) : null}

      <div className="min-w-0">
        <header className="sticky top-0 z-30 border-b border-line bg-canvas/80 backdrop-blur-xl">
          <div className="flex h-16 items-center gap-3 px-4 lg:px-8">
            <button
              className="rounded-md p-2 text-muted hover:text-ink lg:hidden"
              onClick={() => setOpen(true)}
              aria-label="Abrir menú"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-ink">{title}</p>
              <p className="hidden text-[11px] text-faint sm:block">
                AegisCloud · verificación documental
              </p>
            </div>
            <div className="ml-auto flex items-center gap-3">
              <span className="hidden items-center gap-2 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[11px] text-muted sm:flex">
                <span className={cn("h-1.5 w-1.5 rounded-full", healthTone)} />
                API {health?.status === "ok" ? "operativa" : health ? "degradada" : "sin datos"}
              </span>
              <Badge tone="partial" className="hidden sm:inline-flex">
                Demo
              </Badge>
              <ButtonLink href="/research/new" size="sm" className="hidden sm:inline-flex">
                <Plus className="h-3.5 w-3.5" />
                Investigar
              </ButtonLink>
              <span className="grid h-8 w-8 place-items-center rounded-full border border-line-strong bg-elevated font-mono text-[11px] text-muted">
                AC
              </span>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-[1440px] px-4 py-6 lg:px-8 lg:py-8">{children}</main>
      </div>
    </div>
  );
}
