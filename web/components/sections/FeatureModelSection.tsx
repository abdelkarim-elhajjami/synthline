"use client"

import Link from "next/link";
import { useState } from "react";
import { useSynthline } from "@/context/SynthlineContext";
import { readable } from "@/lib/readable";

interface UploadProps {
    id: string;
    title: string;
    help: string;
    accept: string;
    disabled: boolean;
    /** Send the file and return the message to show. */
    upload: (file: File) => Promise<string>;
}

function UploadField({ id, title, help, accept, disabled, upload }: UploadProps) {
    const [uploading, setUploading] = useState(false);
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");

    const handleFile = async (file: File | undefined) => {
        if (!file) return;
        setUploading(true);
        setMessage("");
        setError("");
        try {
            setMessage(await upload(file));
        } catch (e) {
            setError(e instanceof Error ? e.message : "The file could not be uploaded.");
        } finally {
            setUploading(false);
        }
    };

    return (
        <div>
            <label htmlFor={id} className="field-label">{title}</label>
            <p className="field-help mt-1">{help}</p>
            <input
                id={id}
                type="file"
                accept={accept}
                disabled={disabled || uploading}
                onChange={(e) => {
                    void handleFile(e.target.files?.[0]);
                    e.target.value = "";
                }}
                className="file-input mt-3"
            />
            <p className="mt-2 text-sm text-[var(--navy)]" role="status">{uploading ? "Uploading…" : message}</p>
            {error && <p className="notice-error mt-2 p-3 text-sm" role="alert">{error}</p>}
        </div>
    );
}

/** The active domain model, and the files that replace it. */
export function FeatureModelSection() {
    const { fm, usesExampleModel, uploadFeatureModel, uploadGlossary, loadingFM, isGenerating, isOptimizingPrompts } = useSynthline();
    const disabled = loadingFM || isGenerating || isOptimizingPrompts;

    return (
        <section className="border-b border-[var(--line)] px-6 py-5 md:px-9" aria-label="Domain model">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <span className="field-help">Domain model</span>
                <span className="font-serif text-xl text-[var(--navy)]">
                    {usesExampleModel ? "Requirements Engineering" : readable(fm?.data_type ?? "—")}
                </span>
                {usesExampleModel && <Link href="/#model-heading" className="text-link text-sm">Explore it</Link>}
            </div>
            <details className="fold mt-3">
                <summary>Use your own domain</summary>
                <p className="section-lead text-sm">
                    A feature model lists the attributes of the data, their values and the rules between them. Yours replaces the model above.
                </p>
                <div className="grid gap-x-12 gap-y-6 pb-3 pt-5 md:grid-cols-2">
                    <UploadField
                        id="fm-file"
                        title="Feature model"
                        help="An XML file in the FeatureIDE format."
                        accept=".xml"
                        disabled={disabled}
                        upload={async (file) => {
                            await uploadFeatureModel(file);
                            return "Feature model loaded. Choose the values to cover below.";
                        }}
                    />
                    <UploadField
                        id="glossary-file"
                        title="Glossary (optional)"
                        help="A YAML file that defines the values. The definitions are added to the prompts."
                        accept=".yaml,.yml"
                        disabled={disabled}
                        upload={async (file) => {
                            const { entries } = await uploadGlossary(file);
                            return `Glossary loaded, ${entries} definitions.`;
                        }}
                    />
                </div>
            </details>
        </section>
    );
}
