import * as React from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { RequestPrompt } from "@/app/types";
import { diffWords } from "@/lib/word-diff";

interface PromptPreviewProps {
    currentPrompt: string;
    initialPrompts: RequestPrompt[];
    optimizedPrompts: RequestPrompt[];
    revisedPrompts: Record<number, string>;
    currentPromptIndex: number;
    setCurrentPromptIndex: (index: number) => void;
    isGenerating: boolean;
    isOptimizingPrompts: boolean;
    arePromptsOptimized: boolean;
    optimizePrompts: boolean;
}

interface ConfigurationValue {
    id?: string;
    feature: string;
    value: unknown;
}

function formatValue(value: unknown): string {
    return Array.isArray(value) ? value.join(', ') : String(value);
}

export function PromptPreview({
    currentPrompt,
    initialPrompts,
    optimizedPrompts,
    revisedPrompts,
    currentPromptIndex,
    setCurrentPromptIndex,
    isGenerating,
    isOptimizingPrompts,
    arePromptsOptimized,
    optimizePrompts
}: PromptPreviewProps) {
    const [showChanges, setShowChanges] = React.useState(true);

    const showOptimized = optimizePrompts && arePromptsOptimized && optimizedPrompts.length > 0;
    const revisedPrompt = isOptimizingPrompts ? revisedPrompts[currentPromptIndex] : undefined;
    const initialPrompt = initialPrompts[currentPromptIndex]?.prompt || '';

    let displayPrompt = currentPrompt;
    let promptKind = "";
    if (showOptimized) {
        displayPrompt = optimizedPrompts[currentPromptIndex]?.prompt || '';
        promptKind = "Optimized prompt";
    } else if (revisedPrompt) {
        displayPrompt = revisedPrompt;
        promptKind = "Revised prompt (PACE in progress)";
    } else if (initialPrompts.length > 0) {
        displayPrompt = initialPrompt;
        promptKind = "Initial prompt";
    }

    // PACE changes: the optimized or revised prompt compared, word by word, with the initial prompt.
    const comparesWithInitial = promptKind !== "Initial prompt" && !!promptKind && !!initialPrompt;
    const parts = React.useMemo(
        () => (comparesWithInitial && showChanges ? diffWords(initialPrompt, displayPrompt) : null),
        [comparesWithInitial, showChanges, initialPrompt, displayPrompt]
    );
    const hasChanges = !!parts && parts.some((part) => part.kind !== "same");
    const paceScore = showOptimized ? optimizedPrompts[currentPromptIndex]?.score : undefined;

    // The request c = (y, v): the label y with its definition, and the valid configuration v.
    const request = initialPrompts[currentPromptIndex]?.request || {};
    const label = typeof request.classification_label === "string" ? request.classification_label : "";
    const labelDefinition = typeof request.classification_label_def === "string" ? request.classification_label_def : "";
    const configuration = Array.isArray(request.__configuration__)
        ? (request.__configuration__ as ConfigurationValue[])
        : [];

    return (
        <div>
            <div className="flex flex-wrap justify-between items-center mb-3 gap-x-4 gap-y-2">
                <Label className="text-[var(--ink)] text-sm font-semibold whitespace-nowrap">Prompt preview</Label>

                {initialPrompts.length > 1 && (
                    <div className="flex items-center space-x-2 text-sm">
                        <span className="text-[var(--ink-muted)] tabular-nums whitespace-nowrap" aria-live="polite">
                            Request {currentPromptIndex + 1} of {initialPrompts.length}
                        </span>
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setCurrentPromptIndex(Math.max(0, currentPromptIndex - 1))}
                            disabled={currentPromptIndex === 0 || isGenerating || isOptimizingPrompts}
                            className="h-8 px-3 elegant-input text-[var(--ink)] hover:bg-[var(--pale)] hover:border-[var(--navy)]"
                        >
                            Prev
                        </Button>
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setCurrentPromptIndex(Math.min(initialPrompts.length - 1, currentPromptIndex + 1))}
                            disabled={currentPromptIndex === initialPrompts.length - 1 || isGenerating || isOptimizingPrompts}
                            className="h-8 px-3 elegant-input text-[var(--ink)] hover:bg-[var(--pale)] hover:border-[var(--navy)]"
                        >
                            Next
                        </Button>
                    </div>
                )}
            </div>

            {promptKind && (
                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5">
                    <div className="flex items-baseline gap-3">
                        <span className={`text-xs font-semibold uppercase tracking-wide ${promptKind === "Initial prompt" ? "text-[var(--navy)]" : "text-[var(--ochre)]"}`}>
                            {promptKind}
                        </span>
                        {typeof paceScore === "number" && (
                            <span
                                className="text-xs text-[var(--ink-muted)] tabular-nums"
                                title="PACE objective of the retained candidate: Score(B) = α·Align(B) + (1 − α)·Div(B)"
                            >
                                Score {paceScore.toFixed(3)}
                            </span>
                        )}
                    </div>
                    {comparesWithInitial && (
                        <div className="flex items-center gap-2">
                            <Switch id="show-prompt-changes" checked={showChanges} onCheckedChange={setShowChanges} />
                            <Label htmlFor="show-prompt-changes" className="text-xs font-normal text-[var(--ink-muted)] cursor-pointer">
                                Show changes from the initial prompt
                            </Label>
                        </div>
                    )}
                </div>
            )}

            <div
                role="region"
                tabIndex={0}
                aria-label={promptKind || "Prompt preview"}
                className="elegant-input font-mono h-72 resize-y overflow-auto whitespace-pre-wrap break-words px-3 py-2 text-[13px] leading-relaxed text-[var(--ink)]"
            >
                {!displayPrompt ? (
                    <span className="text-[var(--ink-muted)]">Complete the required fields to preview the prompts.</span>
                ) : parts ? (
                    parts.map((part, index) => {
                        if (part.kind === "added") {
                            return /^\s+$/.test(part.text)
                                ? <span key={index}>{part.text}</span>
                                : <ins key={index} className="prompt-added">{part.text}</ins>;
                        }
                        if (part.kind === "removed") {
                            return /^\s+$/.test(part.text)
                                ? null
                                : <del key={index} className="prompt-removed">{part.text}</del>;
                        }
                        return <span key={index}>{part.text}</span>;
                    })
                ) : (
                    displayPrompt
                )}
            </div>

            {hasChanges && (
                <p className="field-help mt-1.5">
                    <ins className="prompt-added">Highlighted</ins>: added by PACE. <del className="prompt-removed">Struck through</del>: removed by PACE.
                </p>
            )}

            {initialPrompts.length > 0 && (
                <div className="mt-3 text-xs text-[var(--ink-muted)]">
                    <div className="font-semibold mb-1.5">
                        Request <i className="font-serif text-sm">c</i> = (<i className="font-serif text-sm">y</i>, <i className="font-serif text-sm">v</i>)
                    </div>
                    <div className="flex flex-wrap gap-2">
                        {label && (
                            <span className="chip-label">
                                Label: {label}
                            </span>
                        )}
                        {labelDefinition && (
                            <span className="chip-label">
                                Label definition: {labelDefinition}
                            </span>
                        )}
                        {configuration.map((item) => (
                            <span key={item.id || item.feature} className="chip">
                                {item.feature}: {formatValue(item.value)}
                            </span>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
