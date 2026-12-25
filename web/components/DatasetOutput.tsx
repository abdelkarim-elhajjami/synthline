"use client"

import { DatasetTexts } from "@/components/DatasetTexts";
import { GenerationResult } from "@/app/types";
import { download } from "@/lib/download";

interface DatasetOutputProps {
    result: GenerationResult;
    downloadFilename: string;
}

const formatCount = (value: number | undefined) =>
    typeof value === "number" ? value.toLocaleString("en-US") : "—";

export function DatasetOutput({ result, downloadFilename }: DatasetOutputProps) {
    const metadata = result.metadata;
    const verification = metadata.alignment_verification || null;
    const filename = `${downloadFilename}_${metadata.run_id}`;
    const model = metadata.llm.split("/").pop();

    const counts: Array<{ term: string; value: string }> = verification
        ? [
            { term: "Generated", value: formatCount(verification.texts_generated) },
            { term: "Rejected", value: formatCount(verification.scores?.rejected?.count) },
            { term: "Accepted", value: formatCount(metadata.texts_retained) },
        ]
        : [
            { term: "Requested", value: formatCount(metadata.texts_requested) },
            { term: "Generated", value: formatCount(metadata.texts_retained) },
        ];

    return (
        <div className="space-y-6">
            <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
                <dl className="flex gap-8">
                    {counts.map(({ term, value }) => (
                        <div key={term} className="flex flex-col-reverse">
                            <dt className="field-help">{term}</dt>
                            <dd className="font-serif text-3xl leading-none text-[var(--navy)] tabular-nums">{value}</dd>
                        </div>
                    ))}
                </dl>
                <div className="flex gap-5 text-sm">
                    <button type="button" className="text-link" onClick={() => download(result.output_content, "text/csv", `${filename}.csv`)}>
                        Download CSV
                    </button>
                    <button type="button" className="text-link" onClick={() => download(JSON.stringify(metadata, null, 2), "application/json", `${filename}_metadata.json`)}>
                        Metadata
                    </button>
                </div>
            </div>

            <p className="field-help">
                Generated with {model}, {metadata.optimized ? "optimized" : "initial"} prompts
                {verification ? `, verified against their request (threshold ${verification.threshold})` : ", not verified"}.
                {verification && verification.deficit > 0 && ` ${formatCount(verification.deficit)} of the ${formatCount(metadata.texts_requested)} requested texts are missing after ${verification.retry_budget} retries.`}
            </p>

            <DatasetTexts key={metadata.run_id} texts={result.texts || []} />
        </div>
    );
}
