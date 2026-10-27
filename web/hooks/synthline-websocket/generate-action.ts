import { RunParameters, GenerationResult, RequestPrompt } from "@/app/types";
import { getSessionId } from "@/lib/session";

import { responseErrorMessage } from "./http-error";
import { OperationError } from "./types";

interface GenerateActionParams {
    parameters: RunParameters;
    checkParameters: () => string;
    apiKeys?: Record<string, string>;
    connectionId: string;
    wsReady: boolean;
    operationId: string;
    arePromptsOptimized: boolean;
    optimizedPrompts: RequestPrompt[];
    setOperationError: (value: OperationError | null) => void;
    setResult: (value: GenerationResult | null) => void;
    setIsGenerating: (value: boolean) => void;
    setStatus: (value: string) => void;
    setProgress: (value: number) => void;
    toUserFriendlyError: (raw: string) => string;
}

export async function runGenerateAction(params: GenerateActionParams): Promise<boolean> {
    const errorMessage = params.checkParameters();
    if (errorMessage) {
        params.setOperationError({ operation: "generation", message: errorMessage });
        return false;
    }

    if (!params.wsReady) {
        params.setOperationError({ operation: "generation", message: "Connecting to server, please wait..." });
        return false;
    }

    params.setResult(null);
    params.setIsGenerating(true);
    params.setStatus("Generating texts");
    params.setOperationError(null);
    params.setProgress(0);

    try {
        const requestData: {
            parameters: Record<string, unknown>;
            connection_id: string;
            operation_id: string;
            api_keys?: Record<string, string>;
        } = {
            parameters: { ...params.parameters },
            connection_id: params.connectionId,
            operation_id: params.operationId,
        };

        if (params.parameters.optimize_prompts && params.arePromptsOptimized && params.optimizedPrompts.length > 0) {
            requestData.parameters.optimized_prompts = params.optimizedPrompts.map((optimized) => ({
                request: optimized.request,
                prompt: optimized.prompt,
                pace_score: optimized.score,
            }));
        }

        if (params.apiKeys) {
            requestData.api_keys = params.apiKeys;
        }

        const response = await fetch("/api/generate-texts", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Session-ID": getSessionId()
            },
            body: JSON.stringify(requestData)
        });

        if (!response.ok) {
            throw new Error(await responseErrorMessage(response, "Generation failed"));
        }
        return true;
    } catch (err) {
        params.setOperationError({
            operation: "generation",
            message: params.toUserFriendlyError(
                err instanceof Error ? err.message : "An error occurred during generation"
            ),
        });
        params.setStatus("Generation failed");
        params.setIsGenerating(false);
        return false;
    }
}
