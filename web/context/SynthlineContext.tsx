"use client"

import { createContext, useContext, ReactNode, useState, useCallback, useEffect, useMemo } from 'react';
import { useRunParameters } from '@/hooks/useRunParameters';
import { useSynthlineWebSocket } from '@/hooks/useSynthlineWebSocket';
import { useModelFetcher, GroupedModels } from '@/hooks/useModelFetcher';
import { CoverageSelection, RunParameters, GenerationResult, RequestPrompt, FMDocument, FMNode } from '@/app/types';
import { OperationError } from '@/hooks/synthline-websocket/types';
import { useFM } from '@/hooks/useFM';
import { example } from '@/lib/example';
import { sameParameters } from '@/lib/same-parameters';
import { resetSession } from '@/lib/session';

// Default feature model of the server (FM_XML_PATH): the one of the example.
const EXAMPLE_FM = 'example/fm.xml';

export interface ApiKeys {
    openai?: string;
    openrouter?: string;
    [key: string]: string | undefined;
}

interface SynthlineContextType {
    parameters: RunParameters;
    setParameter: <K extends keyof RunParameters>(field: K, value: RunParameters[K]) => void;
    checkParameters: () => string;

    fm: FMDocument | null;
    root: FMNode | null;
    index: FMDocument['index'];
    loadingFM: boolean;
    getNode: (nodeId: string) => FMNode | null;
    uploadFeatureModel: (file: File) => Promise<void>;
    uploadGlossary: (file: File) => Promise<{ replaced: boolean; entries: number }>;

    usesExampleModel: boolean;
    /** The coverage selection of the example, or null with another feature model. */
    exampleSelection: CoverageSelection | null;
    /** The choices, the feature model or the glossary differ from the example. */
    canReset: boolean;
    resetToExample: () => void;

    wsReady: boolean;
    progress: number;
    status: string;
    operationError: OperationError | null;
    isGenerating: boolean;
    result: GenerationResult | null;

    isOptimizingPrompts: boolean;
    arePromptsOptimized: boolean;
    optimizationSuccess: string | null;
    currentPrompt: string;
    initialPrompts: RequestPrompt[];
    optimizedPrompts: RequestPrompt[];
    revisedPrompts: Record<number, string>;
    currentPromptIndex: number;
    setCurrentPromptIndex: (index: number) => void;

    apiKeys: ApiKeys;
    setApiKeys: (keys: ApiKeys) => void;

    availableModels: GroupedModels[];
    loadingModels: boolean;
    refreshModels: () => Promise<void>;

    handleOptimizePrompts: () => Promise<void>;
    handleGenerate: () => Promise<void>;
}

const SynthlineContext = createContext<SynthlineContextType | undefined>(undefined);

export function SynthlineProvider({ children }: { children: ReactNode }) {
    const { parameters, setParameter, setParameters } = useRunParameters();
    const { fm, root, index, loadingFM, getNode, uploadFM, uploadGlossary: uploadGlossaryFile } = useFM();
    const [apiKeys, setApiKeys] = useState<ApiKeys>({});
    const [fmVersion, setFmVersion] = useState(0);

    const hasNodeSelection = useCallback((node: FMNode): boolean => {
        const selection = parameters.coverage_selection;
        const values = selection.selected_values[node.id] || [];
        const freeEntryValues = selection.free_entry_values[node.id] || [];
        const selectedFeature = selection.selected_features.includes(node.id);

        if (values.length > 0 || freeEntryValues.length > 0 || selectedFeature) {
            return true;
        }

        const prefix = `${node.id}.`;
        const hasSelectedDescendant = Object.entries(selection.selected_values).some(([key, vals]) => key.startsWith(prefix) && vals.length > 0);
        const hasFreeEntryDescendant = Object.entries(selection.free_entry_values).some(([key, vals]) => key.startsWith(prefix) && vals.length > 0);
        const hasFeatureDescendant = selection.selected_features.some(key => key.startsWith(prefix));

        return hasSelectedDescendant || hasFreeEntryDescendant || hasFeatureDescendant;
    }, [parameters.coverage_selection]);

    /** Check that every mandatory group or free-entry feature has at least one value to cover. */
    const checkCoverageSelection = useCallback((): string => {
        if (!root) return '';

        const selection = parameters.coverage_selection;

        const walk = (node: FMNode): string | null => {
            if (node.node_type === 'alt' || node.node_type === 'or') {
                const selected = selection.selected_values[node.id] || [];
                if (node.mandatory && selected.length === 0) {
                    return `${node.name} is required.`;
                }

                for (const childId of selected) {
                    const child = getNode(childId);
                    if (!child) continue;
                    const childError = walk(child);
                    if (childError) return childError;
                }
                return null;
            }

            const isFreeEntryNode = node.attributes.some(attr => attr.type.toLowerCase() === 'string');
            if (isFreeEntryNode) {
                const values = selection.free_entry_values[node.id] || [];
                if (node.mandatory && values.length === 0) {
                    return `${node.name} is required.`;
                }
            }

            for (const child of node.children) {
                if (!child.mandatory && !hasNodeSelection(child)) {
                    continue;
                }
                const childError = walk(child);
                if (childError) return childError;
            }

            return null;
        };

        return walk(root) || '';
    }, [parameters.coverage_selection, getNode, hasNodeSelection, root]);

    const checkParameters = checkCoverageSelection;

    const { availableModels, loadingModels, refreshModels } = useModelFetcher(apiKeys);

    const cleanApiKeys = useMemo(() => Object.entries(apiKeys).reduce((acc, [key, value]) => {
        if (value) acc[key] = value;
        return acc;
    }, {} as Record<string, string>), [apiKeys]);

    const wsState = useSynthlineWebSocket({
        parameters,
        checkParameters,
        apiKeys: cleanApiKeys,
        fmVersion,
    });

    const uploadFeatureModel = useCallback(async (file: File) => {
        await uploadFM(file);
        // Reset the coverage selection to avoid stale node IDs from the previous model.
        setParameter('coverage_selection', {
            selected_values: {},
            free_entry_values: {},
            selected_features: [],
            or_group_mode: {},
        });
        setParameter('classification_label', '');
        setParameter('classification_label_def', '');
        wsState.resetRuntimeState();
        setFmVersion(v => v + 1);
    }, [setParameter, uploadFM, wsState]);

    const uploadGlossary = useCallback(async (file: File) => {
        const result = await uploadGlossaryFile(file);
        setFmVersion(v => v + 1);
        return result;
    }, [uploadGlossaryFile]);

    const usesExampleModel = !!fm?.source_path.endsWith(EXAMPLE_FM);

    // Start from the choices of the example.
    useEffect(() => {
        if (usesExampleModel) setParameters(example.parameters);
    }, [usesExampleModel, setParameters]);

    const canReset = useMemo(
        () => !!fm && (!usesExampleModel || fmVersion > 0 || !sameParameters(parameters, example.parameters)),
        [fm, usesExampleModel, fmVersion, parameters]
    );

    const resetToExample = useCallback(() => {
        if (usesExampleModel && fmVersion === 0) {
            wsState.resetRuntimeState();
            setParameters(example.parameters);
        } else {
            // Another feature model or glossary was uploaded: start a new session.
            resetSession();
            window.location.reload();
        }
    }, [usesExampleModel, fmVersion, setParameters, wsState]);

    const value = {
        parameters,
        setParameter,
        checkParameters,
        fm,
        root,
        index,
        loadingFM,
        getNode,
        uploadFeatureModel,
        uploadGlossary,
        apiKeys,
        setApiKeys,
        availableModels,
        loadingModels,
        refreshModels,
        ...wsState,
        usesExampleModel,
        exampleSelection: usesExampleModel ? example.parameters.coverage_selection : null,
        canReset,
        resetToExample,
    };

    return (
        <SynthlineContext.Provider value={value}>
            {children}
        </SynthlineContext.Provider>
    );
}

export function useSynthline() {
    const context = useContext(SynthlineContext);
    if (context === undefined) {
        throw new Error('useSynthline must be used within a SynthlineProvider');
    }
    return context;
}
