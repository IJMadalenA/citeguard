import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto flex max-w-lg flex-col items-center gap-3 rounded-2xl border border-line bg-surface px-8 py-14 text-center">
      <p className="font-mono text-xs text-faint">404</p>
      <h1 className="text-lg font-medium text-ink">Recurso no encontrado</h1>
      <p className="text-sm text-muted">El run o documento que buscas no existe.</p>
      <Link href="/" className="text-sm text-verified hover:underline">
        Volver al overview
      </Link>
    </div>
  );
}
