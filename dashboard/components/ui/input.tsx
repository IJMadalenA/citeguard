import { cn } from "@/lib/utils";

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink outline-none placeholder:text-faint focus:border-verified/60 focus:ring-2 focus:ring-verified/10",
        className,
      )}
      {...props}
    />
  );
}

export function Textarea({
  className,
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        "w-full rounded-lg border border-line bg-surface px-3 py-3 text-sm leading-6 text-ink outline-none placeholder:text-faint focus:border-verified/60 focus:ring-2 focus:ring-verified/10",
        className,
      )}
      {...props}
    />
  );
}

export function Select({ className, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "h-10 rounded-lg border border-line bg-surface px-3 text-sm text-ink outline-none focus:border-verified/60 focus:ring-2 focus:ring-verified/10",
        className,
      )}
      {...props}
    />
  );
}
