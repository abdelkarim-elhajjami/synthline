"use client"

import * as React from "react";

import { Button } from "@/components/ui/button";
import { LabelSection } from "@/components/sections/LabelSection";
import { FeatureModelSection } from "@/components/sections/FeatureModelSection";
import { CoverageSelectionSection } from "@/components/sections/CoverageSelectionSection";
import { GenerationSection } from "@/components/sections/GenerationSection";
import { DatasetOutput } from "@/components/DatasetOutput";
import { SynthlineProvider, useSynthline } from "@/context/SynthlineContext";

function SynthlineContent() {
  const {
    operationError,
    result,
    status,
    progress,
    isGenerating,
    handleGenerate,
    isOptimizingPrompts,
    parameters,
    apiKeys,
    root,
  } = useSynthline();
  const errorBannerRef = React.useRef<HTMLDivElement | null>(null);

  React.useEffect(() => {
    if (!operationError || !errorBannerRef.current) {
      return;
    }

    errorBannerRef.current.scrollIntoView({
      behavior: "smooth",
      block: "center",
    });
  }, [operationError]);

  // Check if the selected model requires a key that's missing
  const missingKeyMessage = React.useMemo(() => {
    const model = parameters.llm || '';
    if (model.startsWith('openrouter/') && !apiKeys.openrouter) {
      return 'OpenRouter API key required';
    }
    if (model.startsWith('openai/') && !apiKeys.openai) {
      return 'OpenAI API key required';
    }
    return null;
  }, [parameters.llm, apiKeys]);

  const isGenerateDisabled = isGenerating || isOptimizingPrompts || !parameters.llm || !!missingKeyMessage;

  return (
    <div className="min-h-screen">

      <header className="bg-[var(--navy)] border-b-4 border-[var(--gold)] py-10 mb-12 text-center">
        <h1 className="font-serif text-5xl md:text-6xl font-semibold tracking-tight text-white mb-3">
          Synthline
        </h1>
        <p className="text-white/90 text-lg md:text-xl">
          Constraint-driven synthetic data generation for text classification
        </p>
      </header>

      <main className="container mx-auto pb-12 px-6 max-w-5xl">

        {operationError && (
          <div
            ref={errorBannerRef}
            role="alert"
            aria-live="assertive"
            className="notice-error sticky top-4 z-20 p-4 mb-8 shadow-sm animate-in slide-in-from-top-2"
          >
            <p className="font-semibold mb-1">
              {operationError.operation === "optimization" ? "Prompt optimization failed" : "Generation failed"}
            </p>
            <p className="whitespace-pre-line">{operationError.message}</p>
          </div>
        )}

        <div className="space-y-8">
          <FeatureModelSection />

          {root && (
            <>
              <div className="elegant-divider"></div>

              <LabelSection />

              <div className="elegant-divider"></div>

              <CoverageSelectionSection />

              <div className="elegant-divider"></div>

              <GenerationSection />

              <div className="space-y-4 pt-6">
                <Button
                  onClick={handleGenerate}
                  disabled={isGenerateDisabled}
                  title={missingKeyMessage || undefined}
                  className="elegant-button w-full py-6 text-lg disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {isGenerating ? 'Generating texts…' : missingKeyMessage || 'Generate texts'}
                </Button>

                {isGenerating && (
                  <div className="space-y-2 animate-in fade-in" aria-live="polite">
                    <div className="flex items-center justify-between gap-4">
                      <span className="text-sm text-[var(--ink-muted)] truncate">{status || "Generating texts"}</span>
                      <span className="text-sm font-medium text-[var(--ink-muted)] whitespace-nowrap">{Math.round(progress)}%</span>
                    </div>
                    <div className="h-2 bg-[var(--pale)] rounded-full overflow-hidden">
                      <div
                        className="h-full bg-[var(--gold)] rounded-full transition-all duration-300"
                        style={{ width: `${progress}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>

              {result && (
                <div className="animate-in slide-in-from-bottom-10 fade-in duration-500">
                  <DatasetOutput
                    result={result}
                    status={status}
                    downloadFilename={
                      `${(parameters.classification_label || 'output').trim().replace(/[^a-z0-9]+/gi, '_').toLowerCase()}_${parameters.target_texts || 0}_${new Date().toISOString().split('T')[0]}`
                    }
                  />
                </div>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}

export default function SynthlineApp() {
  return (
    <SynthlineProvider>
      <SynthlineContent />
    </SynthlineProvider>
  );
}
