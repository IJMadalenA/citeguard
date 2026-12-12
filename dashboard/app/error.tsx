"use client";

import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="mx-auto flex max-w-lg flex-col items-center gap-4 rounded-2xl border border-rejected/25 bg-rejected/5 px-8 py-14 text-center">
      <span className="grid h-11 w-11 place-items-center rounded-xl border border-rejected/30 bg-rejected/10">
        <AlertTriangle className="h-5 w-5 text-rejected" />
      </span>
      <h1 className="text-lg font-medium text-ink">No se pudo cargar la consola</h1>
      <p className="text-sm text-muted">
        Comprueba que la API de CiteGuard está levantada y que el BFF tiene acceso a ella.
      </p>
      <Button variant="secondary" onClick={reset}>
        <RotateCcw className="h-4 w-4" />
        Reintentar
      </Button>
    </div>
  );
}
