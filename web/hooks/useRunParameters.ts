import { useState, useCallback } from "react";
import { RunParameters } from "@/app/types";

const initialParameters: RunParameters = {
    classification_label: "",
    classification_label_def: "",
    coverage_selection: {
        selected_values: {},
        free_entry_values: {},
        selected_features: [],
        or_group_mode: {},
    },

    llm: "",
    temperature: 1.0,
    top_p: 1.0,
    samples_per_prompt: 5,
    optimize_prompts: false,
    pace_iterations: 3,
    pace_actor_critic_calls: 4,
    pace_candidates: 2,
    pace_alpha: 0.5,

    verify_alignment: false,
    verify_threshold: 0.5,

    target_texts: 10
};

export function useRunParameters() {
    const [parameters, setParameters] = useState<RunParameters>(initialParameters);

    const setParameter = useCallback(<K extends keyof RunParameters>(field: K, value: RunParameters[K]) => {
        setParameters(prev => ({ ...prev, [field]: value }));
    }, []);

    return {
        parameters,
        setParameter,
        setParameters
    };
}
