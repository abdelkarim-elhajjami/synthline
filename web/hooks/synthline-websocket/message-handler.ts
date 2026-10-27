import { RequestPrompt, GenerationResult } from "@/app/types";
import { Dispatch, SetStateAction } from "react";

import { OperationType, OperationError } from "./types";

interface MessageHandlerDeps {
    setProgress: Dispatch<SetStateAction<number>>;
    setRevisedPrompts: Dispatch<SetStateAction<Record<number, string>>>;
    setCurrentPrompt: (value: string) => void;
    setIsOptimizingPrompts: (value: boolean) => void;
    setArePromptsOptimized: (value: boolean) => void;
    setOptimizationSuccess: (value: string | null) => void;
    setOptimizedPrompts: (value: RequestPrompt[]) => void;
    setCurrentPromptIndex: (value: number) => void;
    setIsGenerating: (value: boolean) => void;
    setResult: (value: GenerationResult | null) => void;
    setStatus: (value: string) => void;
    setOperationError: (value: OperationError | null) => void;
    toUserFriendlyError: (rawMessage: string) => string;
    getActiveOperationId: (operation: OperationType) => string | null;
    clearActiveOperationId: (operation: OperationType, operationId?: string) => void;
}

export function createMessageHandler(deps: MessageHandlerDeps) {
    const setProgressMonotonic = (nextProgress: unknown): void => {
        if (typeof nextProgress !== "number" || Number.isNaN(nextProgress)) {
            return;
        }
        const clamped = Math.max(0, Math.min(100, nextProgress));
        deps.setProgress((previous) => Math.max(previous, clamped));
    };

    const resolveOperationType = (data: any): OperationType | null => {
        if (data?.operation === "generation" || data?.operation === "optimization") {
            return data.operation;
        }
        if (data?.type === "verification_progress" || data?.type === "generation_complete" || data?.type === "complete") {
            return "generation";
        }
        if (data?.type === "optimization_complete" || data?.type === "prompt_update") {
            return "optimization";
        }
        return null;
    };

    const shouldHandleOperationEvent = (data: any): boolean => {
        const operation = resolveOperationType(data);
        if (!operation) {
            return true;
        }
        if (typeof data?.operation_id !== "string" || !data.operation_id) {
            return false;
        }
        const activeOperationId = deps.getActiveOperationId(operation);
        return !!activeOperationId && activeOperationId === data.operation_id;
    };

    return (data: any): void => {
        if (!shouldHandleOperationEvent(data)) {
            return;
        }

        switch (data.type) {
            case "progress":
                setProgressMonotonic(data.progress);
                if (typeof data.message === "string" && data.message.trim()) {
                    deps.setStatus(data.message);
                }
                break;

            case "prompt_update":
                // Best revised prompt so far for this request, while PACE runs
                if (typeof data.request_index === "number") {
                    const requestIndex = data.request_index;
                    deps.setRevisedPrompts((previous) => ({ ...previous, [requestIndex]: data.prompt }));
                } else {
                    deps.setCurrentPrompt(data.prompt);
                }
                break;

            case "verification_progress":
                setProgressMonotonic(data.progress);
                deps.setStatus(typeof data.message === "string" ? data.message : "Verifying alignment");
                break;

            case "optimization_complete":
                deps.setIsOptimizingPrompts(false);
                deps.setProgress(100);
                deps.clearActiveOperationId("optimization", data.operation_id);
                deps.setOptimizedPrompts(
                    data.optimized_prompts.map((optimized: {
                        prompt: string;
                        score: number;
                        request: Record<string, unknown>;
                    }) => ({
                        request: optimized.request,
                        prompt: optimized.prompt,
                        score: optimized.score
                    }))
                );
                deps.setArePromptsOptimized(true);
                deps.setRevisedPrompts({});
                deps.setCurrentPromptIndex(0);
                deps.setOptimizationSuccess("Prompts optimized.");
                deps.setStatus("Optimization complete");
                setTimeout(() => deps.setOptimizationSuccess(null), 10000);
                break;

            case "generation_complete":
                deps.setIsGenerating(false);
                deps.setProgress(100);
                deps.clearActiveOperationId("generation", data.operation_id);
                deps.setResult({
                    texts: data.texts,
                    output_content: data.output_content,
                    metadata: data.metadata,
                });
                deps.setStatus("Generation complete");
                break;

            case "error": {
                const rawMessage = typeof data.message === "string" ? data.message : "Unexpected backend error";
                const operation: OperationType = typeof data.operation === "string"
                    ? data.operation
                    : (rawMessage.toLowerCase().includes("optimization error") ? "optimization" : "generation");
                deps.setOperationError({
                    operation,
                    message: deps.toUserFriendlyError(rawMessage),
                });
                if (operation === "optimization") {
                    deps.setIsOptimizingPrompts(false);
                    deps.clearActiveOperationId("optimization", data.operation_id);
                } else {
                    deps.setIsGenerating(false);
                    deps.clearActiveOperationId("generation", data.operation_id);
                }
                break;
            }

            case "complete":
                if (typeof data.progress === "number") {
                    setProgressMonotonic(data.progress);
                } else {
                    setProgressMonotonic(100);
                }
                if (typeof data.message === "string" && data.message.trim()) {
                    deps.setStatus(data.message);
                }
                deps.clearActiveOperationId("generation", data.operation_id);
                break;
        }
    };
}
