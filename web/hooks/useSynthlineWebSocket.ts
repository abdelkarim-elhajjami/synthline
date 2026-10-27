import { useRef, useState } from "react";
import { v4 as uuidv4 } from "uuid";

import { RequestPrompt, GenerationResult, RunParameters } from "@/app/types";
import { toUserFriendlyError } from "@/hooks/synthline-websocket/error-utils";
import { runGenerateAction } from "@/hooks/synthline-websocket/generate-action";
import { createMessageHandler } from "@/hooks/synthline-websocket/message-handler";
import { runOptimizeAction } from "@/hooks/synthline-websocket/optimize-action";
import { usePreviewSync } from "@/hooks/synthline-websocket/preview-sync";
import { useSocketLifecycle } from "@/hooks/synthline-websocket/socket-lifecycle";
import { OperationType, OperationError } from "@/hooks/synthline-websocket/types";

interface UseSynthlineWebSocketProps {
    parameters: RunParameters;
    checkParameters: () => string;
    apiKeys?: Record<string, string>;
    fmVersion?: number;
}

export function useSynthlineWebSocket({ parameters, checkParameters, apiKeys, fmVersion = 0 }: UseSynthlineWebSocketProps) {
    const [connectionId] = useState(() => uuidv4());
    const [progress, setProgress] = useState(0);
    const [status, setStatus] = useState("");
    const [operationError, setOperationError] = useState<OperationError | null>(null);

    // Prompts: initial prompts (Promptline), optimized prompts (PACE)
    const [isOptimizingPrompts, setIsOptimizingPrompts] = useState(false);
    const [arePromptsOptimized, setArePromptsOptimized] = useState(false);
    const [optimizationSuccess, setOptimizationSuccess] = useState<string | null>(null);
    const [currentPrompt, setCurrentPrompt] = useState("");
    const [initialPrompts, setInitialPrompts] = useState<RequestPrompt[]>([]);
    const [optimizedPrompts, setOptimizedPrompts] = useState<RequestPrompt[]>([]);
    const [revisedPrompts, setRevisedPrompts] = useState<Record<number, string>>({});
    const [currentPromptIndex, setCurrentPromptIndex] = useState(0);

    // Generation state
    const [isGenerating, setIsGenerating] = useState(false);
    const [result, setResult] = useState<GenerationResult | null>(null);

    const activeOperationIdsRef = useRef<Record<OperationType, string | null>>({
        generation: null,
        optimization: null,
    });

    const setActiveOperationId = (operation: OperationType, operationId: string | null) => {
        activeOperationIdsRef.current[operation] = operationId;
    };

    const getActiveOperationId = (operation: OperationType): string | null => {
        return activeOperationIdsRef.current[operation];
    };

    const clearActiveOperationId = (operation: OperationType, operationId?: string) => {
        const current = activeOperationIdsRef.current[operation];
        if (!operationId || current === operationId) {
            activeOperationIdsRef.current[operation] = null;
        }
    };

    const resetRuntimeState = () => {
        setProgress(0);
        setStatus("");
        setOperationError(null);
        setIsOptimizingPrompts(false);
        setArePromptsOptimized(false);
        setOptimizationSuccess(null);
        setCurrentPrompt("");
        setInitialPrompts([]);
        setOptimizedPrompts([]);
        setRevisedPrompts({});
        setCurrentPromptIndex(0);
        setIsGenerating(false);
        setResult(null);
        setActiveOperationId("generation", null);
        setActiveOperationId("optimization", null);
    };

    const socketMessageHandler = createMessageHandler({
        setProgress,
        setRevisedPrompts,
        setCurrentPrompt,
        setIsOptimizingPrompts,
        setArePromptsOptimized,
        setOptimizationSuccess,
        setOptimizedPrompts,
        setCurrentPromptIndex,
        setIsGenerating,
        setResult,
        setStatus,
        setOperationError,
        toUserFriendlyError,
        getActiveOperationId,
        clearActiveOperationId,
    });

    const wsReady = useSocketLifecycle({
        connectionId,
        onMessage: socketMessageHandler,
    });

    usePreviewSync({
        parameters,
        checkParameters,
        fmVersion,
        setCurrentPrompt,
        setInitialPrompts,
        setCurrentPromptIndex,
        setArePromptsOptimized,
        setOptimizedPrompts,
        setRevisedPrompts,
    });

    const handleOptimizePrompts = async () => {
        const operationId = uuidv4();
        setActiveOperationId("optimization", operationId);
        const started = await runOptimizeAction({
            parameters,
            checkParameters,
            apiKeys,
            connectionId,
            operationId,
            wsReady,
            setOperationError,
            setIsOptimizingPrompts,
            setResult,
            setProgress,
            setStatus,
            toUserFriendlyError,
        });
        if (!started) {
            clearActiveOperationId("optimization", operationId);
        }
    };

    const handleGenerate = async () => {
        const operationId = uuidv4();
        setActiveOperationId("generation", operationId);
        const started = await runGenerateAction({
            parameters,
            checkParameters,
            apiKeys,
            connectionId,
            operationId,
            wsReady,
            arePromptsOptimized,
            optimizedPrompts,
            setOperationError,
            setResult,
            setIsGenerating,
            setStatus,
            setProgress,
            toUserFriendlyError,
        });
        if (!started) {
            clearActiveOperationId("generation", operationId);
        }
    };

    return {
        progress,
        status,
        operationError,
        currentPrompt,
        isGenerating,
        isOptimizingPrompts,
        result,
        optimizationSuccess,
        arePromptsOptimized,
        initialPrompts,
        optimizedPrompts,
        revisedPrompts,
        currentPromptIndex,
        setCurrentPromptIndex,
        wsReady,
        resetRuntimeState,
        handleOptimizePrompts,
        handleGenerate
    };
}
