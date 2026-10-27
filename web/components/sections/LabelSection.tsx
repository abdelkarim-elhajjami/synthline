"use client"

import { SingleInputField } from "@/components/SingleInputField";
import { useSynthline } from '@/context/SynthlineContext';

export function LabelSection() {
    const { parameters, setParameter, isGenerating, isOptimizingPrompts } = useSynthline();
    const isDisabled = isGenerating || isOptimizingPrompts;

    return (
        <section className="space-y-3">
            <h2 className="section-heading">Label</h2>
            <p className="section-lead">
                The label <i className="font-serif">y</i> of the generation requests, with its definition.
            </p>
            <div className="elegant-card p-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <SingleInputField
                        fieldName="classification_label"
                        placeholder="Enter the label"
                        label="Label"
                        value={parameters.classification_label || ''}
                        onInputChange={setParameter}
                        disabled={isDisabled}
                    />
                    <SingleInputField
                        fieldName="classification_label_def"
                        placeholder="Enter the label definition"
                        label="Label definition"
                        value={parameters.classification_label_def || ''}
                        onInputChange={setParameter}
                        disabled={isDisabled}
                    />
                </div>
            </div>
        </section>
    );
}
