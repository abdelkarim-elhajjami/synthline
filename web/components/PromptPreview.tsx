import * as React from "react";
import { PromptText } from "@/components/PromptText";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { RequestPrompt } from "@/app/types";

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
        promptKind = "Prompt being optimized";
    } else if (initialPrompts.length > 0) {
        displayPrompt = initialPrompt;
        promptKind = "Initial prompt";
    }

    const comparesWithInitial = promptKind !== "Initial prompt" && !!promptKind && !!initialPrompt;
    const paceScore = showOptimized ? optimizedPrompts[currentPromptIndex]?.score : undefined;

    return (
        <div>
            <div className="flex flex-wrap justify-between items-center mb-3 gap-x-4 gap-y-2">
                <span className="field-label">{promptKind || "Prompt"}</span>

                {initialPrompts.length > 1 && (
                    <div className="flex items-center space-x-2 text-sm">
                        <span className="text-[var(--ink-muted)] tabular-nums whitespace-nowrap" aria-live="polite">
                            {currentPromptIndex + 1} of {initialPrompts.length}
                        </span>
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setCurrentPromptIndex(Math.max(0, currentPromptIndex - 1))}
                            disabled={currentPromptIndex === 0 || isGenerating || isOptimizingPrompts}
                            className="elegant-outline"
                        >
                            Previous
                        </Button>
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setCurrentPromptIndex(Math.min(initialPrompts.length - 1, currentPromptIndex + 1))}
                            disabled={currentPromptIndex === initialPrompts.length - 1 || isGenerating || isOptimizingPrompts}
                            className="elegant-outline"
                        >
                            Next
                        </Button>
                    </div>
                )}
            </div>

            {comparesWithInitial && (
                <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5">
                    <div className="flex items-center gap-2">
                        <Switch id="show-prompt-changes" checked={showChanges} onCheckedChange={setShowChanges} />
                        <Label htmlFor="show-prompt-changes" className="cursor-pointer text-sm font-normal text-[var(--ink-muted)]">
                            Show changes from the initial prompt
                        </Label>
                    </div>
                    {typeof paceScore === "number" && (
                        <span
                            className="field-help tabular-nums"
                            title="Score of the prompt kept by PACE, from its alignment and its diversity"
                        >
                            Score {paceScore.toFixed(3)}
                        </span>
                    )}
                </div>
            )}

            {displayPrompt ? (
                <PromptText
                    prompt={displayPrompt}
                    initialPrompt={comparesWithInitial && showChanges ? initialPrompt : undefined}
                    label={promptKind || "Prompt preview"}
                />
            ) : (
                <p className="prompt-box p-5 text-sm text-[var(--ink-muted)]">Choose the values to cover to read the prompts.</p>
            )}
        </div>
    );
}
