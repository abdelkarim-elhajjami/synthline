"use client"

import { useEffect, useId, useState } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RunParameters } from "@/app/types";

interface SingleInputFieldProps {
    fieldName: "classification_label" | "classification_label_def";
    placeholder: string;
    label: string;
    value: string;
    onInputChange: <K extends keyof RunParameters>(field: K, value: RunParameters[K]) => void;
    disabled?: boolean;
}

/** A text field whose value is applied on Enter or when the field loses focus. */
export function SingleInputField({
    fieldName,
    placeholder,
    label,
    value,
    onInputChange,
    disabled
}: SingleInputFieldProps) {
    const [draft, setDraft] = useState(value);
    const inputId = useId();

    useEffect(() => setDraft(value), [value]);

    const applyDraft = () => {
        const next = draft.trim();
        if (next !== value) onInputChange(fieldName, next);
    };

    return (
        <div className="space-y-2">
            <Label htmlFor={inputId} className="field-label">{label}</Label>
            <Input
                id={inputId}
                type="text"
                placeholder={placeholder}
                className="elegant-input"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onBlur={applyDraft}
                onKeyDown={(e) => e.key === "Enter" && applyDraft()}
                disabled={disabled}
            />
        </div>
    );
}
