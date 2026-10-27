"use client"

import { useEffect, useState } from "react";
import { CircleCheck } from "lucide-react";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { useSynthline } from '@/context/SynthlineContext';
import { RequiredLabel } from "@/components/RequiredLabel";

const fileInputClass =
    "block w-full text-sm text-[var(--ink-muted)] file:mr-4 file:py-2 file:px-4 file:rounded-md file:border file:border-[var(--line)] file:bg-[var(--pale)] file:text-[var(--ink)] file:font-medium hover:file:border-[var(--navy)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gold)] rounded-md";

export function FeatureModelSection() {
    const { uploadFeatureModel, uploadGlossary, fm, root, loadingFM, isGenerating, isOptimizingPrompts } = useSynthline();
    const [fmFile, setFmFile] = useState<File | null>(null);
    const [glossaryFile, setGlossaryFile] = useState<File | null>(null);
    const [uploadingFM, setUploadingFM] = useState(false);
    const [uploadingGlossary, setUploadingGlossary] = useState(false);
    const [fmStatus, setFmStatus] = useState<string | null>(null);
    const [fmError, setFmError] = useState<string | null>(null);
    const [glossaryStatus, setGlossaryStatus] = useState<string | null>(null);
    const [glossaryError, setGlossaryError] = useState<string | null>(null);

    const isDisabled = loadingFM || uploadingFM || uploadingGlossary || isGenerating || isOptimizingPrompts;
    const featureCount = fm ? Object.keys(fm.index).length : 0;
    const constraintCount = fm?.constraints.length ?? 0;

    useEffect(() => {
        if (!fmStatus) return;
        const timeoutId = window.setTimeout(() => setFmStatus(null), 4000);
        return () => window.clearTimeout(timeoutId);
    }, [fmStatus]);

    useEffect(() => {
        if (!glossaryStatus) return;
        const timeoutId = window.setTimeout(() => setGlossaryStatus(null), 4000);
        return () => window.clearTimeout(timeoutId);
    }, [glossaryStatus]);

    const handleFMUpload = async () => {
        if (!fmFile || isDisabled) return;
        setUploadingFM(true);
        setFmError(null);
        setFmStatus(null);

        try {
            await uploadFeatureModel(fmFile);
            setFmStatus(root ? "Feature model replaced." : "Feature model uploaded.");
            setFmFile(null);
        } catch (e) {
            const message = e instanceof Error ? e.message : "Failed to upload the feature model.";
            setFmError(message);
        } finally {
            setUploadingFM(false);
        }
    };

    const handleGlossaryUpload = async () => {
        if (!glossaryFile || isDisabled) return;
        setUploadingGlossary(true);
        setGlossaryError(null);
        setGlossaryStatus(null);

        try {
            const result = await uploadGlossary(glossaryFile);
            setGlossaryStatus(result.replaced ? "Contextual glossary replaced." : "Contextual glossary uploaded.");
            setGlossaryFile(null);
        } catch (e) {
            const message = e instanceof Error ? e.message : "Failed to upload the contextual glossary.";
            setGlossaryError(message);
        } finally {
            setUploadingGlossary(false);
        }
    };

    return (
        <section className="space-y-3">
            <h2 className="section-heading">Feature model</h2>
            <p className="section-lead">
                Output of Phase 1 (Domain Constraint Specification): the FM and, optionally, a contextual glossary that maps feature values to their definitions.
            </p>
            <div className="elegant-card p-4 md:p-5 space-y-4">
                {fm && root && (
                    <div className="flex items-start gap-2.5 rounded-md border border-[var(--line)] bg-[var(--pale)] px-3 py-2.5 text-sm">
                        <CircleCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--navy)]" aria-hidden="true" />
                        <p className="text-[var(--ink)]">
                            <span className="font-semibold">Active feature model</span>
                            <span className="text-[var(--ink-muted)]">
                                {" "}· target data type {fm.data_type} · {featureCount} features · {constraintCount} cross-tree constraint{constraintCount === 1 ? "" : "s"}
                            </span>
                        </p>
                    </div>
                )}

                <div className="space-y-2">
                    <Label htmlFor="fm-file" className="text-[var(--ink)] text-sm font-semibold">
                        <RequiredLabel required>Feature model (.xml)</RequiredLabel>
                    </Label>
                    <div className="grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_auto] gap-3 items-center">
                        <input
                            id="fm-file"
                            type="file"
                            accept=".xml"
                            disabled={isDisabled}
                            onChange={(e) => {
                                setFmStatus(null);
                                setFmError(null);
                                setFmFile(e.target.files?.[0] || null);
                            }}
                            className={fileInputClass}
                        />
                        <Button
                            onClick={handleFMUpload}
                            disabled={isDisabled || !fmFile}
                            className="elegant-button w-44 justify-center"
                        >
                            {uploadingFM ? "Uploading…" : root ? "Replace FM" : "Upload FM"}
                        </Button>
                    </div>
                </div>

                {fmStatus && (
                    <div className="notice text-sm p-3" role="status">
                        {fmStatus}
                    </div>
                )}

                {fmError && (
                    <div className="notice-error text-sm p-3" role="alert">
                        {fmError}
                    </div>
                )}

                <div className="h-px bg-[var(--line)] my-2" />

                <div className="space-y-2 pt-1">
                    <Label htmlFor="glossary-file" className="text-[var(--ink)] text-sm font-semibold">
                        Contextual glossary (.yaml)
                    </Label>
                    <div className="grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_auto] gap-3 items-center">
                        <input
                            id="glossary-file"
                            type="file"
                            accept=".yaml,.yml"
                            disabled={isDisabled}
                            onChange={(e) => {
                                setGlossaryStatus(null);
                                setGlossaryError(null);
                                setGlossaryFile(e.target.files?.[0] || null);
                            }}
                            className={fileInputClass}
                        />
                        <Button
                            onClick={handleGlossaryUpload}
                            disabled={isDisabled || !glossaryFile}
                            className="elegant-button w-44 justify-center"
                        >
                            {uploadingGlossary ? "Uploading…" : "Add glossary"}
                        </Button>
                    </div>
                </div>

                {glossaryStatus && (
                    <div className="notice text-sm p-3" role="status">
                        {glossaryStatus}
                    </div>
                )}

                {glossaryError && (
                    <div className="notice-error text-sm p-3" role="alert">
                        {glossaryError}
                    </div>
                )}
            </div>
            {!root && (
                <div className="text-center text-[var(--ink-muted)] pt-1">
                    {loadingFM ? "Loading the feature model…" : "Upload a feature model to select the values to cover."}
                </div>
            )}
        </section>
    );
}
