import { useEffect, useState } from "react";
import { Check, Copy } from "lucide-react";

/** A command the visitor can copy. Reports honestly when the browser blocks clipboard access. */
export function CopyCommand({ command, label }: { command: string; label?: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  useEffect(() => {
    if (state === "idle") return;
    const timer = setTimeout(() => setState("idle"), 2200);
    return () => clearTimeout(timer);
  }, [state]);
  async function copy() {
    try {
      await navigator.clipboard.writeText(command);
      setState("copied");
    } catch {
      setState("failed");
    }
  }
  return (
    <div className="copy-command">
      {label && <span className="copy-label">{label}</span>}
      <div>
        <code>{command}</code>
        <button type="button" onClick={copy} aria-label={`Copy command: ${command}`}>
          {state === "copied" ? <Check size={16} /> : <Copy size={16} />}
          <span aria-live="polite">
            {state === "copied" ? "Copied" : state === "failed" ? "Select and copy" : "Copy"}
          </span>
        </button>
      </div>
    </div>
  );
}
