import { RunParameters } from "@/app/types";

/** Order the lists and the keys, which follow the order of the clicks. */
function normalize(value: unknown): unknown {
    if (Array.isArray(value)) return [...value].sort();
    if (value === null || typeof value !== "object") return value;
    return Object.entries(value)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([key, entry]) => [key, JSON.stringify(normalize(entry))].join(":"));
}

export function sameParameters(a: RunParameters, b: RunParameters): boolean {
    return JSON.stringify(normalize(a)) === JSON.stringify(normalize(b));
}
