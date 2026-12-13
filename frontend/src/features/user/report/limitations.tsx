import { AlertTriangle, ChevronDown } from "lucide-react";

/** 结论边界：默认折叠，仅用左侧琥珀竖线提示，避免整块警示色压迫阅读。 */
export function Limitations({ items }: { items: string[] }) {
  if (items.length === 0) return null;

  return (
    <details className="group rounded-lg border-l-2 border-warning/70 bg-muted/30 px-3 py-2">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 text-xs font-medium text-muted-foreground">
        <AlertTriangle className="size-3.5 text-warning" />
        结论边界与免责
        <ChevronDown className="ml-auto size-3.5 transition-transform group-open:rotate-180" />
      </summary>
      <ul className="mt-2 space-y-1 pl-1 text-xs leading-relaxed text-muted-foreground">
        {items.map((item) => (
          <li key={item} className="flex gap-1.5">
            <span className="text-warning">·</span>
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
