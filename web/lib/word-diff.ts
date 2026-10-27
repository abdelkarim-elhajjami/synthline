/** One part of a word-level comparison of two texts. */
export interface DiffPart {
    kind: "same" | "added" | "removed";
    text: string;
}

// Above this many cells (words of the changed parts, multiplied), the texts are not compared.
const MAX_CELLS = 4_000_000;

/**
 * Compare two texts word by word, whitespace included, with the longest common
 * subsequence. Returns null when the changed parts are too long to compare.
 */
export function diffWords(before: string, after: string): DiffPart[] | null {
    const a = before.split(/(\s+)/).filter(Boolean);
    const b = after.split(/(\s+)/).filter(Boolean);

    // The common start and end need no comparison (PACE often keeps the constraints and adds guidance).
    let start = 0;
    while (start < a.length && start < b.length && a[start] === b[start]) start++;
    let endA = a.length;
    let endB = b.length;
    while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
        endA--;
        endB--;
    }

    const changedA = a.slice(start, endA);
    const changedB = b.slice(start, endB);
    const n = changedA.length;
    const m = changedB.length;
    if ((n + 1) * (m + 1) > MAX_CELLS) return null;

    // common[i * width + j]: length of the longest common subsequence of changedA[i:] and changedB[j:]
    const width = m + 1;
    const common = new Uint32Array((n + 1) * width);
    for (let i = n - 1; i >= 0; i--) {
        for (let j = m - 1; j >= 0; j--) {
            common[i * width + j] = changedA[i] === changedB[j]
                ? common[(i + 1) * width + j + 1] + 1
                : Math.max(common[(i + 1) * width + j], common[i * width + j + 1]);
        }
    }

    const parts: DiffPart[] = [];
    const push = (kind: DiffPart["kind"], text: string) => {
        if (!text) return;
        const last = parts[parts.length - 1];
        if (last && last.kind === kind) {
            last.text += text;
        } else {
            parts.push({ kind, text });
        }
    };

    push("same", a.slice(0, start).join(""));
    let i = 0;
    let j = 0;
    while (i < n && j < m) {
        if (changedA[i] === changedB[j]) {
            push("same", changedA[i]);
            i++;
            j++;
        } else if (common[(i + 1) * width + j] >= common[i * width + j + 1]) {
            push("removed", changedA[i]);
            i++;
        } else {
            push("added", changedB[j]);
            j++;
        }
    }
    while (i < n) push("removed", changedA[i++]);
    while (j < m) push("added", changedB[j++]);
    push("same", a.slice(endA).join(""));

    return parts;
}
