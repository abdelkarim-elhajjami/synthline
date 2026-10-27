import { RunParameters, GenerationResult } from "@/app/types";
import { getSessionId } from "@/lib/session";

import { responseErrorMessage } from "./http-error";
import { OperationError } from "./types";

interface OptimizeActionParams {
    parameters: RunParameters;
    checkParameters: () => string;
    apiKeys?: Record<string, string>;
    connectionId: string;
    wsReady: boolean;
    operationId: string;
    setOperationError: (value: OperationError | null) => void;
    setIsOptimizingPrompts: (value: boolean) => void;
    setResult: (value: GenerationResult | null) => void;
    setProgress: (value: number) => void;
    setStatus: (value: string) => void;
    toUserFriendlyError: (raw: string) => string;
}

export async function runOptimizeAction(params: OptimizeActionParams): Promise<boolean> {
    const errorMessage = params.checkParameters();
    if (errorMessage) {
        params.setOperationError({ operation: "optimization", message: errorMessage });
        return false;
    }

    if (!params.wsReady) {
        params.setOperationError({ operation: "optimization", message: "Connecting to server, please wait..." });
        return false;
    }

    params.setIsOptimizingPrompts(true);
    params.setResult(null);
    params.setOperationError(null);
    params.setProgress(0);
    params.setStatus("Optimizing prompts");

    try {
        const response = await fetch("/api/optimize-prompts", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Session-ID": getSessionId()
            },
            body: JSON.stringify({
                parameters: params.parameters,
                connection_id: params.connectionId,
                operation_id: params.operationId,
                api_keys: params.apiKeys
            })
        });

        if (!response.ok) {
            throw new Error(await responseErrorMessage(response, "Prompt optimization failed"));
        }
        return true;
    } catch (err) {
        params.setOperationError({
            operation: "optimization",
            message: params.toUserFriendlyError(
                err instanceof Error ? err.message : "An error occurred during prompt optimization"
            ),
        });
        params.setIsOptimizingPrompts(false);
        return false;
    }
}
