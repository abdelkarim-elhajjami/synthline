"use client"

import { useState } from "react";
import { PromptText } from "@/components/PromptText";
import { SelectableTagGroup } from "@/components/SelectableTagGroup";
import { download } from "@/lib/download";
import { example } from "@/lib/example";
import { readable } from "@/lib/readable";

const { initialPrompts, optimizedPrompts, result } = example;
const { texts, metadata, output_content } = result;
const verification = metadata.alignment_verification || null;

const { selected_values, free_entry_values } = example.parameters.coverage_selection;
const chosenValues = Object.values({ ...free_entry_values, ...selected_values }).flat().map((value) => value.split(".").pop()!);

/** The attributes covered with several values, which tell the configurations apart. */
const dimensions = Object.keys(texts[0])
    .filter((key) => key !== "Text" && key !== "Label")
    .map((key) => ({ key, values: chosenOrder(texts.map((row) => String(row[key]))) }))
    .filter(({ values }) => values.length > 1);

/** The distinct values, in the order of the coverage selection. */
function chosenOrder(values: string[]): string[] {
    return [...new Set(values)].sort((a, b) => chosenValues.indexOf(a) - chosenValues.indexOf(b));
}

/** The value of an attribute in a request, where the keys are full paths of the feature model. */
function requestValue(request: Record<string, unknown>, attribute: string): string {
    const key = Object.keys(request).find((path) => path.endsWith(`.${attribute}`));
    return key ? String(request[key]).split(".").pop()! : "";
}

/** The prompt and the texts of one configuration at a time. */
export function RecordedRun() {
    const [configuration, setConfiguration] = useState<Record<string, string>>(
        () => Object.fromEntries(dimensions.map(({ key, values }) => [key, values[0]]))
    );
    const [showsInitial, setShowsInitial] = useState(false);

    const matches = (valueOf: (attribute: string) => string) =>
        dimensions.every(({ key }) => valueOf(key) === configuration[key]);
    const promptIndex = optimizedPrompts.findIndex(({ request }) => matches((key) => requestValue(request, key)));
    const isUnchanged = initialPrompts[promptIndex].prompt === optimizedPrompts[promptIndex].prompt;
    const rows = texts.filter((row) => matches((key) => String(row[key])));

    return (
        <div className="workspace">
            <div className="flex flex-wrap gap-x-10 gap-y-5 border-b border-[var(--line)] p-6 md:px-9">
                {dimensions.map(({ key, values }) => (
                    <div key={key} className="space-y-2">
                        <p className="field-label">{readable(key)}</p>
                        <SelectableTagGroup
                            ariaLabel={readable(key)}
                            options={values.map((value) => ({ value, label: readable(value) }))}
                            selected={configuration[key]}
                            onToggle={(value) => setConfiguration((current) => ({ ...current, [key]: value }))}
                        />
                    </div>
                ))}
            </div>

            <div className="grid lg:grid-cols-2">
                <section className="min-w-0 border-b border-[var(--line)] p-6 md:p-9 lg:border-b-0 lg:border-r" aria-labelledby="prompt-heading">
                    <div className="mb-4 flex flex-wrap items-baseline justify-between gap-3">
                        <h3 id="prompt-heading" className="font-serif text-2xl text-[var(--navy)]">The prompt</h3>
                        {!isUnchanged && (
                            <button type="button" className="text-link text-sm" onClick={() => setShowsInitial(!showsInitial)}>
                                {showsInitial ? "Show the optimized prompt" : "Show the initial prompt"}
                            </button>
                        )}
                    </div>
                    <p className="field-help mb-4">
                        Built from the chosen values and their definitions
                        {isUnchanged && ", and kept unchanged by the optimization"}
                        {!isUnchanged && !showsInitial && ", then optimized by an actor-critic loop"}.
                    </p>
                    <PromptText
                        prompt={(showsInitial ? initialPrompts : optimizedPrompts)[promptIndex].prompt}
                        initialPrompt={showsInitial ? undefined : initialPrompts[promptIndex].prompt}
                        label="Prompt"
                    />
                </section>

                <section className="min-w-0 p-6 md:p-9" aria-labelledby="texts-heading">
                    <h3 id="texts-heading" className="font-serif text-2xl text-[var(--navy)]">The texts</h3>
                    <p className="field-help mt-4">{rows.length} texts for this configuration, all labeled {String(texts[0].Label)}.</p>
                    <ol className="mt-2 max-h-[38rem] divide-y divide-[var(--line)] overflow-auto pr-3" tabIndex={0} aria-labelledby="texts-heading">
                        {rows.map((row) => (
                            <li key={String(row.Text)} className="break-words py-4 text-[15px] leading-relaxed">{String(row.Text)}</li>
                        ))}
                    </ol>
                </section>
            </div>

            <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-6 border-t border-[var(--line)] p-6 md:px-9">
                <div className="flex flex-wrap items-center gap-x-10 gap-y-4">
                    {verification && (
                        <dl className="flex gap-8">
                            {[
                                ["Generated", verification.texts_generated],
                                ["Rejected", verification.scores.rejected.count],
                                ["Kept", metadata.texts_retained],
                            ].map(([term, count]) => (
                                <div key={term} className="flex flex-col-reverse">
                                    <dt className="field-help">{term}</dt>
                                    <dd className="font-serif text-3xl leading-none text-[var(--navy)] tabular-nums">{count}</dd>
                                </div>
                            ))}
                        </dl>
                    )}
                    <p className="field-help max-w-sm">
                        A separate model compares each text with its request. Rejected texts are generated again.
                    </p>
                </div>
                <div className="flex gap-5 text-sm">
                    <button type="button" className="text-link" onClick={() => download(output_content, "text/csv", "synthline_example.csv")}>
                        Download CSV
                    </button>
                    <button type="button" className="text-link" onClick={() => download(JSON.stringify(metadata, null, 2), "application/json", "synthline_example_metadata.json")}>
                        Metadata
                    </button>
                </div>
            </div>
        </div>
    );
}
