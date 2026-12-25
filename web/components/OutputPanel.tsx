"use client"

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { DatasetOutput } from "@/components/DatasetOutput";
import { ProgressBar } from "@/components/ProgressBar";
import { PromptPreview } from "@/components/PromptPreview";
import { useSynthline } from "@/context/SynthlineContext";
import { cn } from "@/lib/utils";

type View = "texts" | "prompts";

/** The right side of the workspace: the texts of the last run and the prompts of the current choices. */
export function OutputPanel() {
    const {
        result, status, progress, isGenerating, isOptimizingPrompts, parameters,
        currentPrompt, initialPrompts, optimizedPrompts, revisedPrompts, currentPromptIndex,
        setCurrentPromptIndex, arePromptsOptimized,
    } = useSynthline();
    const [view, setView] = useState<View>("prompts");

    // Follow the run: prompts while PACE edits them, then the generated texts.
    useEffect(() => {
        if (isOptimizingPrompts) setView("prompts");
        else if (isGenerating) setView("texts");
    }, [isGenerating, isOptimizingPrompts]);

    const label = (parameters.classification_label || "output").trim().replace(/[^a-z0-9]+/gi, "_").toLowerCase();
    const date = new Date().toISOString().split("T")[0];

    const tab = (name: View, title: string, count: number) => (
        <button
            type="button"
            aria-pressed={view === name}
            onClick={() => setView(name)}
            className={cn("tab", view === name && "selected")}
        >
            {title}
            {count > 0 && <span className="tabular-nums opacity-60">{count}</span>}
        </button>
    );

    return (
        <div className="min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b border-[var(--line)]">
                <div className="flex gap-6" role="group" aria-label="Output">
                    {tab("texts", "Texts", result?.texts.length ?? 0)}
                    {tab("prompts", "Prompts", initialPrompts.length)}
                </div>
            </div>

            <div className="pt-6">
                {isGenerating && <ProgressBar status={status || "Generating texts"} progress={progress} />}

                {view === "texts" && !isGenerating && (
                    result ? (
                        <DatasetOutput result={result} downloadFilename={`${label}_${result.texts.length}_${date}`} />
                    ) : (
                        <div className="py-16 text-center">
                            <p className="font-serif text-xl text-[var(--navy)]">No texts yet</p>
                            <p className="mx-auto mt-2 max-w-sm text-sm text-[var(--ink-muted)]">
                                {initialPrompts.length > 0
                                    ? "The prompts are ready. Choose a model below to generate the texts."
                                    : "Choose the values to cover. The prompts are built as you choose."}
                            </p>
                            {initialPrompts.length > 0 && (
                                <Button variant="outline" className="mt-5 elegant-outline" onClick={() => setView("prompts")}>
                                    Read the prompts
                                </Button>
                            )}
                        </div>
                    )
                )}

                {view === "prompts" && (
                    <PromptPreview
                        currentPrompt={currentPrompt}
                        initialPrompts={initialPrompts}
                        optimizedPrompts={optimizedPrompts}
                        revisedPrompts={revisedPrompts}
                        currentPromptIndex={currentPromptIndex}
                        setCurrentPromptIndex={setCurrentPromptIndex}
                        isGenerating={isGenerating}
                        isOptimizingPrompts={isOptimizingPrompts}
                        arePromptsOptimized={arePromptsOptimized}
                        optimizePrompts={parameters.optimize_prompts}
                    />
                )}
            </div>
        </div>
    );
}
