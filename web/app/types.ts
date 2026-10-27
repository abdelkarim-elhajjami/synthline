export type FMNodeType = 'and' | 'alt' | 'or' | 'feature';
export type OrGroupMode = 'split' | 'combine';

export interface FMAttribute {
    name: string;
    type: string;
    unit: string;
}

export interface FMNode {
    id: string;
    name: string;
    path: string;
    node_type: FMNodeType;
    group_type: FMNodeType;
    mandatory: boolean;
    abstract: boolean;
    parent_id?: string | null;
    depth: number;
    attributes: FMAttribute[];
    children: FMNode[];
}

export interface FMIndexEntry {
    id: string;
    name: string;
    path: string;
    node_type: FMNodeType;
    group_type: FMNodeType;
    mandatory: boolean;
    abstract: boolean;
    parent_id?: string | null;
    depth: number;
    attributes: FMAttribute[];
    children_ids: string[];
    is_string_feature: boolean;
}

export interface FMConstraint {
    operator: string;
    operands: FMConstraint[];
    variable?: string | null;
}

export interface FMDocument {
    source_path: string;
    root: FMNode;
    data_type: string;
    index: Record<string, FMIndexEntry>;
    constraints: FMConstraint[];
}

/** The values the user chooses to cover, possibly several per group (never a configuration). */
export interface CoverageSelection {
    selected_values: Record<string, string[]>;
    free_entry_values: Record<string, string[]>;
    selected_features: string[];
    or_group_mode: Record<string, OrGroupMode>;
}

/** The parameters of one generation run, sent as they are to the server. */
export interface RunParameters {
    classification_label?: string;
    classification_label_def?: string;

    coverage_selection: CoverageSelection;

    llm: string;
    temperature: number;
    top_p: number;
    samples_per_prompt: number;
    optimize_prompts: boolean;
    pace_iterations: number;
    pace_actor_critic_calls: number;
    pace_candidates: number;
    pace_alpha: number;

    verify_alignment: boolean;
    verify_threshold: number;

    target_texts: number;
}

/** One row of the synthetic dataset: the text, its label, and its configuration values. */
export interface TextRow {
    [key: string]: unknown;
}

export interface ScoreStats {
    count: number;
    min: number | null;
    mean: number | null;
    max: number | null;
}

export interface PromptSummary {
    prompt: string;
    configuration: Record<string, string | string[]>;
    texts_retained: number;
    optimized: boolean;
    pace_score?: number;
    pace?: {
        iterations: number;
        actor_critic_calls: number;
        candidates: number;
        alpha: number;
    };
}

export interface AlignmentVerification {
    threshold: number;
    retry_budget: number;
    attempts_used: number;
    texts_requested: number;
    texts_accepted: number;
    deficit: number;
    termination_reason: string;
    scores: { accepted: ScoreStats; rejected: ScoreStats };
    texts_generated: number;
    accepted_per_attempt: number[];
    attempt_trace: Array<{
        attempt: number;
        texts_verified: number;
        accepted: number;
        rejected: number;
        accepted_added: number;
        rejected_requests: number;
        duration_ms: number;
    }>;
}

export interface GenerationMetadata {
    run_id: string;
    timestamp_utc: string;
    llm: string;
    temperature: number;
    top_p: number;
    texts_requested: number;
    texts_retained: number;
    samples_per_prompt: number;
    verify: boolean;
    verify_threshold: number | null;
    optimized: boolean;
    duration_seconds: number;
    alignment_verification: false | AlignmentVerification;
    prompts: PromptSummary[];
    warnings?: string[];
}

export interface GenerationResult {
    texts: TextRow[];
    output_path?: string;
    output_content: string;
    metadata: GenerationMetadata;
}

/** The prompt of one generation request c = (y, v): initial (Promptline) or optimized (PACE). */
export interface RequestPrompt {
    request: Record<string, unknown>;
    prompt: string;
    score: number;
}
