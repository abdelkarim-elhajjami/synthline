import data from "@/data/example.json";
import { FMConstraint, FMNode, GenerationResult, RequestPrompt, RunParameters } from "@/app/types";

/** A recorded run with its domain model (scripts/record_example.py). */
export interface Example {
    fm: { root: FMNode; constraints: FMConstraint[] };
    glossary: Record<string, string>;
    parameters: RunParameters;
    initialPrompts: RequestPrompt[];
    optimizedPrompts: RequestPrompt[];
    result: GenerationResult;
}

export const example = data as unknown as Example;
