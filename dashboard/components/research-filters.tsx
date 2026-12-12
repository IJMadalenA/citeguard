"use client";

import { Search, X } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

export function ResearchFilters() {
  const router = useRouter();
  const params = useSearchParams();
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [status, setStatus] = useState(params.get("status") ?? "");

  function apply(nextQuery = query, nextStatus = status) {
    const search = new URLSearchParams();
    if (nextQuery.trim()) search.set("q", nextQuery.trim());
    if (nextStatus) search.set("status", nextStatus);
    router.push(`/research${search.size ? `?${search.toString()}` : ""}`);
  }

  const hasFilters = Boolean(params.get("q") || params.get("status"));

  return (
    <form
      className="flex flex-col gap-2 sm:flex-row sm:items-center"
      onSubmit={(event) => {
        event.preventDefault();
        apply();
      }}
    >
      <div className="relative min-w-0 flex-1">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-faint" />
        <Input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Buscar por pregunta…"
          className="pl-9"
          aria-label="Buscar investigaciones"
        />
      </div>
      <Select
        value={status}
        onChange={(event) => {
          setStatus(event.target.value);
          apply(query, event.target.value);
        }}
        aria-label="Filtrar por estado"
      >
        <option value="">Todos los estados</option>
        <option value="answered">Respondida</option>
        <option value="partial_answer">Parcial</option>
        <option value="insufficient_evidence">Sin evidencia</option>
        <option value="budget_exceeded">Presupuesto agotado</option>
        <option value="failed">Fallida</option>
      </Select>
      <Button type="submit" variant="secondary">
        Filtrar
      </Button>
      {hasFilters ? (
        <Button
          type="button"
          variant="ghost"
          onClick={() => {
            setQuery("");
            setStatus("");
            router.push("/research");
          }}
        >
          <X className="h-4 w-4" />
          Limpiar
        </Button>
      ) : null}
    </form>
  );
}
