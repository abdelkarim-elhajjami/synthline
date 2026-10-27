import { RunParameters, RequestPrompt } from "@/app/types";
import { getSessionId } from "@/lib/session";
import { useEffect } from "react";

interface PreviewSyncParams {
    parameters: RunParameters;
    checkParameters: () => string;
    fmVersion: number;
    setCurrentPrompt: (value: string) => void;
    setInitialPrompts: (value: RequestPrompt[]) => void;
    setCurrentPromptIndex: (value: number) => void;
    setArePromptsOptimized: (value: boolean) => void;
    setOptimizedPrompts: (value: RequestPrompt[]) => void;
    setRevisedPrompts: (value: Record<number, string>) => void;
}

/** Instantiate the initial prompts (one per request) whenever the run parameters change. */
export function usePreviewSync(params: PreviewSyncParams): void {
    const {
        parameters,
        checkParameters,
        fmVersion,
        setCurrentPrompt,
        setInitialPrompts,
        setCurrentPromptIndex,
        setArePromptsOptimized,
        setOptimizedPrompts,
        setRevisedPrompts,
    } = params;

    const fetchPreview = async () => {
        const selection = parameters.coverage_selection;
        const hasSelections =
            Object.values(selection.selected_values || {}).some((value) => value && value.length > 0) ||
            Object.values(selection.free_entry_values || {}).some((value) => value && value.length > 0) ||
            (selection.selected_features || []).length > 0;

        const checkError = checkParameters();

        if (!checkError && hasSelections) {
            try {
                const response = await fetch("/api/instantiate-prompts", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-Session-ID": getSessionId()
                    },
                    body: JSON.stringify({ parameters })
                });

                if (response.ok) {
                    const data = await response.json();
                    if (data.prompts?.length > 0) {
                        setInitialPrompts(data.prompts);
                        setCurrentPromptIndex(0);
                    } else {
                        setInitialPrompts([]);
                        setCurrentPrompt("");
                    }
                }
            } catch (error) {
                console.error("Prompt instantiation failed:", error);
            }
        } else {
            setCurrentPrompt("");
            setInitialPrompts([]);
        }
    };

    useEffect(() => {
        let cancelled = false;
        setArePromptsOptimized(false);
        setOptimizedPrompts([]);
        setRevisedPrompts({});

        const run = async () => {
            if (!cancelled) {
                await fetchPreview();
            }
        };
        void run();

        return () => {
            cancelled = true;
        };
    }, [
        JSON.stringify(parameters.coverage_selection),
        parameters.classification_label,
        parameters.classification_label_def,
        parameters.samples_per_prompt,
        parameters.optimize_prompts,
        parameters.llm,
        checkParameters,
        fmVersion,
        setArePromptsOptimized,
        setOptimizedPrompts,
        setRevisedPrompts,
    ]);
}
