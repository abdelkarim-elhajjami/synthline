import * as React from "react";
import { diffWords } from "@/lib/word-diff";

interface PromptTextProps {
    prompt: string;
    /** Highlight the changes from this prompt. */
    initialPrompt?: string;
    label: string;
}

export function PromptText({ prompt, initialPrompt, label }: PromptTextProps) {
    const parts = React.useMemo(
        () => (initialPrompt ? diffWords(initialPrompt, prompt) : null),
        [initialPrompt, prompt]
    );
    const hasRemovals = !!parts && parts.some((part) => part.kind === "removed" && part.text.trim());
    const hasChanges = !!parts && parts.some((part) => part.kind !== "same");

    return (
        <>
            <div
                role="region"
                tabIndex={0}
                aria-label={label}
                className="prompt-box max-h-[34rem] overflow-auto whitespace-pre-wrap break-words p-5 font-mono text-[13px] leading-relaxed text-[var(--ink)]"
            >
                {parts ? (
                    parts.map((part, index) => {
                        if (part.kind === "same" || !part.text.trim()) {
                            return part.kind === "removed" ? null : <span key={index}>{part.text}</span>;
                        }
                        return part.kind === "added"
                            ? <ins key={index} className="prompt-added">{part.text}</ins>
                            : <del key={index} className="prompt-removed">{part.text}</del>;
                    })
                ) : (
                    prompt
                )}
            </div>
            {hasChanges && (
                <p className="field-help mt-1.5">
                    <ins className="prompt-added">Highlighted</ins>: added.
                    {hasRemovals && <> <del className="prompt-removed">Struck through</del>: removed.</>}
                </p>
            )}
        </>
    );
}
