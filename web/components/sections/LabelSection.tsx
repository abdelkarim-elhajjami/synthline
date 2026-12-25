"use client"

import { SingleInputField } from "@/components/SingleInputField";
import { useSynthline } from "@/context/SynthlineContext";

export function LabelSection() {
    const { parameters, setParameter, isGenerating, isOptimizingPrompts } = useSynthline();
    const isDisabled = isGenerating || isOptimizingPrompts;

    return (
        <div className="space-y-5">
            <SingleInputField
                fieldName="classification_label"
                placeholder="Usability"
                label="Class"
                value={parameters.classification_label || ""}
                onInputChange={setParameter}
                disabled={isDisabled}
            />
            <SingleInputField
                fieldName="classification_label_def"
                placeholder="What the class means"
                label="Definition"
                value={parameters.classification_label_def || ""}
                onInputChange={setParameter}
                disabled={isDisabled}
            />
        </div>
    );
}
