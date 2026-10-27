"use client"

import { Button } from "@/components/ui/button";
import { DatasetTexts } from "@/components/DatasetTexts";
import { GenerationResult } from "@/app/types";

interface DatasetOutputProps {
    result: GenerationResult;
    status: string;
    downloadFilename: string;
}

const formatCount = (value: number | undefined) =>
    typeof value === "number" ? value.toLocaleString("en-US") : "—";

export function DatasetOutput({ result, status, downloadFilename }: DatasetOutputProps) {
    const runSuffix = `_${result.metadata.run_id}`;
    const metadata = result.metadata;
    const verification = metadata.alignment_verification || null;

    const downloadCSV = () => {
        const blob = new Blob([result.output_content], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${downloadFilename}${runSuffix}.csv`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    };

    const downloadMetadata = () => {
        const blob = new Blob([JSON.stringify(result.metadata, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${downloadFilename}${runSuffix}_metadata.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    };

    const counts: Array<{ term: string; value: string }> = [
        { term: "Texts requested", value: formatCount(metadata.texts_requested) },
        { term: "Texts retained", value: formatCount(metadata.texts_retained) },
    ];
    if (verification) {
        counts.push(
            { term: "Texts generated", value: formatCount(verification.texts_generated) },
            { term: "Accepted (AV)", value: formatCount(verification.texts_accepted) },
            { term: "Rejected (AV)", value: formatCount(verification.scores?.rejected?.count) },
            { term: "Deficit", value: formatCount(verification.deficit) },
        );
    }

    return (
        <div className="elegant-card p-6 mt-8 space-y-4">
            <div className="flex flex-wrap justify-between items-center gap-3">
                <h3 className="section-heading text-xl">Synthetic dataset</h3>
                <div className="flex items-center gap-2">
                    <Button
                        onClick={downloadCSV}
                        className="elegant-button"
                    >
                        Download CSV
                    </Button>
                    <Button
                        onClick={downloadMetadata}
                        variant="outline"
                        className="border-[var(--navy)] text-[var(--navy)] bg-white hover:bg-[var(--pale)] hover:text-[var(--navy)]"
                    >
                        Download metadata
                    </Button>
                </div>
            </div>

            <dl className="grid grid-cols-2 md:grid-cols-3 gap-x-6 gap-y-3">
                {counts.map(({ term, value }) => (
                    <div key={term}>
                        <dt className="field-help">{term}</dt>
                        <dd className="text-lg font-semibold text-[var(--ink)] tabular-nums">{value}</dd>
                    </div>
                ))}
            </dl>

            <p className="text-[var(--ink-muted)] text-sm whitespace-pre-line">
                {metadata.optimized ? "Optimized prompts (PACE)" : "Initial prompts"}
                {verification ? `, AV threshold τ = ${verification.threshold}, retry budget r = ${verification.retry_budget}` : ""}
                {status ? `. ${status}.` : "."}
            </p>

            <DatasetTexts key={metadata.run_id} texts={result.texts || []} />
        </div>
    );
}
