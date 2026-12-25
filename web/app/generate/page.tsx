"use client"

import { useEffect, useRef } from "react";

import { OutputPanel } from "@/components/OutputPanel";
import { CoverageSelectionSection } from "@/components/sections/CoverageSelectionSection";
import { FeatureModelSection } from "@/components/sections/FeatureModelSection";
import { GenerationSection } from "@/components/sections/GenerationSection";
import { LabelSection } from "@/components/sections/LabelSection";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { SynthlineProvider, useSynthline } from "@/context/SynthlineContext";

function Workspace() {
    const {
        fm, root, loadingFM, operationError, isGenerating, isOptimizingPrompts, canReset, resetToExample,
    } = useSynthline();
    const workspaceRef = useRef<HTMLDivElement>(null);

    // The progress and the errors of a run appear at the top of the workspace.
    useEffect(() => {
        if (operationError || isGenerating || isOptimizingPrompts) {
            workspaceRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
        }
    }, [operationError, isGenerating, isOptimizingPrompts]);

    return (
        <main className="page-width -mt-14 space-y-14 pb-24">
            <div ref={workspaceRef} className="workspace">
                <FeatureModelSection />
                {operationError && (
                    <div role="alert" className="notice-error m-6 mb-0 p-4">
                        <p className="font-semibold">
                            {operationError.operation === "optimization" ? "The prompts could not be optimized" : "The texts could not be generated"}
                        </p>
                        <p className="mt-1 whitespace-pre-line text-sm">{operationError.message}</p>
                    </div>
                )}
                {root ? (
                    <div className="grid lg:grid-cols-[minmax(0,5fr)_minmax(0,8fr)]">
                        <section className="space-y-5 border-b border-[var(--line)] p-6 md:p-9 lg:border-b-0 lg:border-r" aria-labelledby="choices-heading">
                            <div className="flex flex-wrap items-baseline justify-between gap-3">
                                <h2 id="choices-heading" className="section-heading">What to generate</h2>
                                {canReset && (
                                    <button type="button" className="text-link text-sm" onClick={resetToExample} disabled={isGenerating || isOptimizingPrompts}>
                                        Reset
                                    </button>
                                )}
                            </div>
                            <LabelSection />
                            <CoverageSelectionSection key={fm?.data_type} />
                        </section>
                        <section className="p-6 md:p-9" aria-label="Output">
                            <OutputPanel />
                        </section>
                    </div>
                ) : (
                    <p className="p-16 text-center text-[var(--ink-muted)]" role="status">
                        {loadingFM ? "Loading the domain model…" : "The domain model could not be loaded. Upload a feature model above."}
                    </p>
                )}
            </div>

            {root && <GenerationSection />}
        </main>
    );
}

export default function GeneratePage() {
    return (
        <SynthlineProvider>
            <SiteHeader current="/generate">
                <div className="pb-24 pt-8 md:pt-10">
                    <h1 className="font-serif text-4xl font-medium leading-tight tracking-tight md:text-5xl">Generate your own texts</h1>
                    <p className="mt-4 max-w-2xl text-lg leading-relaxed text-white/80">
                        The choices of the example are already filled in. Change them, read the prompts, then generate with your own API key.
                    </p>
                </div>
            </SiteHeader>
            <Workspace />
            <SiteFooter />
        </SynthlineProvider>
    );
}
