"use client";

import { ArrowRight, Check, Loader2, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { ProxyError, proxyPost } from "@/lib/client";
import { cn } from "@/lib/utils";

const examples = [
  "¿Qué retención aplica POL-001 v2 a las copias cifradas y qué SLA cubre el borrado?",
  "¿Qué código de error devuelve la API cuando el token falta, expiró o fue revocado?",
  "¿Cómo se firma un webhook y cuál es la ventana de tolerancia?",
  "¿Qué límites de rate limiting aplican al plan Enterprise en eu-west?",
];

const stages = [
  "Planificación de subconsultas",
  "Recuperación híbrida",
  "Evaluación de cobertura",
  "Síntesis atribuida",
  "Quote gate determinista",
  "Panel de votación",
  "Resolución de consenso",
];

export function ResearchForm() {
  const router = useRouter();
  const [question, setQuestion] = useState("");
  const [rounds, setRounds] = useState(2);
  const [includeDeprecated, setIncludeDeprecated] = useState(false);
  const [maxCost, setMaxCost] = useState("");
  const [running, setRunning] = useState(false);
  const [stage, setStage] = useState(-1);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timer.current) window.clearInterval(timer.current);
    };
  }, []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (question.trim().length < 5 || running) return;
    setRunning(true);
    setError(null);
    setStage(0);
    timer.current = window.setInterval(() => {
      setStage((current) => Math.min(current + 1, stages.length - 1));
    }, 320);
    try {
      const [result] = await Promise.all([
        proxyPost<{ run_id: string }>("/research", {
          question: question.trim(),
          max_retrieval_rounds: rounds,
          include_deprecated: includeDeprecated,
          max_cost_usd: maxCost ? Number(maxCost) : null,
        }),
        new Promise((resolve) => window.setTimeout(resolve, 1900)),
      ]);
      router.push(`/research/${result.run_id}`);
    } catch (cause) {
      setError(
        cause instanceof ProxyError
          ? cause.message
          : "No se pudo ejecutar la investigación.",
      );
      setRunning(false);
      setStage(-1);
      if (timer.current) window.clearInterval(timer.current);
    }
  }

  return (
    <form onSubmit={submit} className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
      <div className="space-y-4">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Pregunta de investigación</CardTitle>
              <p className="mt-1 text-xs text-muted">
                El sistema la descompone en 1–4 subconsultas atómicas.
              </p>
            </div>
            <span className="font-mono text-[11px] text-faint">{question.length}/2000</span>
          </CardHeader>
          <CardContent className="space-y-4">
            <Textarea
              value={question}
              onChange={(event) => setQuestion(event.target.value.slice(0, 2000))}
              rows={6}
              placeholder="Ej. ¿Qué retención aplica POL-001 v2 a las copias cifradas y qué SLA cubre el borrado?"
              disabled={running}
              autoFocus
            />
            <div className="grid gap-3 sm:grid-cols-3">
              <label className="space-y-1.5 text-xs text-muted">
                <span className="block uppercase tracking-[0.12em] text-faint">Rondas</span>
                <select
                  value={rounds}
                  onChange={(event) => setRounds(Number(event.target.value))}
                  disabled={running}
                  className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink outline-none focus:border-verified/60"
                >
                  <option value={1}>1 ronda</option>
                  <option value={2}>2 rondas</option>
                  <option value={3}>3 rondas</option>
                </select>
              </label>
              <label className="space-y-1.5 text-xs text-muted">
                <span className="block uppercase tracking-[0.12em] text-faint">Coste máx. USD</span>
                <Input
                  type="number"
                  min={0}
                  max={0.2}
                  step={0.01}
                  value={maxCost}
                  onChange={(event) => setMaxCost(event.target.value)}
                  placeholder="0.20"
                  disabled={running}
                />
              </label>
              <label className="flex items-end gap-2 pb-2 text-xs text-muted">
                <input
                  type="checkbox"
                  checked={includeDeprecated}
                  onChange={(event) => setIncludeDeprecated(event.target.checked)}
                  disabled={running}
                  className="h-4 w-4 rounded border-line-strong bg-surface accent-[#3ddc97]"
                />
                Incluir derogados
              </label>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Preguntas de ejemplo</CardTitle>
              <p className="mt-1 text-xs text-muted">
                Casos del benchmark: léxicos, compuestos, multi-hop y trampa.
              </p>
            </div>
            <Sparkles className="h-4 w-4 text-partial" />
          </CardHeader>
          <CardContent className="grid gap-2">
            {examples.map((example) => (
              <button
                key={example}
                type="button"
                onClick={() => setQuestion(example)}
                disabled={running}
                className="rounded-lg border border-line bg-surface px-3 py-2 text-left text-xs leading-5 text-muted transition hover:border-line-strong hover:text-ink disabled:opacity-50"
              >
                {example}
              </button>
            ))}
          </CardContent>
        </Card>

        {error ? (
          <div className="rounded-lg border border-rejected/30 bg-rejected/10 px-4 py-3 text-sm text-rejected">
            {error}
          </div>
        ) : null}

        <div className="flex items-center justify-between gap-3">
          <p className="text-[11px] text-faint">
            Provider fake determinista · sin llamadas externas · latencia simulada
          </p>
          <Button type="submit" disabled={running || question.trim().length < 5} size="lg">
            {running ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Investigando…
              </>
            ) : (
              <>
                Ejecutar investigación
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </Button>
        </div>
      </div>

      <Card className="h-fit">
        <CardHeader>
          <div>
            <CardTitle>Qué ocurre al ejecutar</CardTitle>
            <p className="mt-1 text-xs text-muted">Pipeline real, con dos compuertas.</p>
          </div>
        </CardHeader>
        <CardContent className="space-y-1">
          {stages.map((label, index) => {
            const done = running && index < stage;
            const active = running && index === stage;
            return (
              <div key={label} className="flex items-center gap-3 py-1.5">
                <span
                  className={cn(
                    "grid h-6 w-6 place-items-center rounded-full border text-[10px]",
                    done
                      ? "border-verified/30 bg-verified/10 text-verified"
                      : active
                        ? "border-evidence/40 bg-evidence/10 text-evidence"
                        : "border-line-strong bg-surface text-faint",
                  )}
                >
                  {done ? (
                    <Check className="h-3 w-3" />
                  ) : active ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : (
                    index + 1
                  )}
                </span>
                <span
                  className={cn(
                    "text-xs",
                    done || active ? "text-ink" : "text-faint",
                  )}
                >
                  {label}
                </span>
              </div>
            );
          })}
          <div className="mt-3 rounded-lg border border-line bg-surface px-3 py-2 text-[11px] leading-5 text-muted">
            Si el pool de evidencia queda vacío, el run termina en{" "}
            <span className="font-mono text-rejected">INSUFFICIENT_EVIDENCE</span> sin sintetizar.
          </div>
        </CardContent>
      </Card>
    </form>
  );
}
