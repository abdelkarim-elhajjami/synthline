"use client"

import { useId, useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { RunParameters } from "@/app/types";

interface SingleInputFieldProps {
    fieldName: keyof RunParameters;
    placeholder: string;
    label: string;
    value: string;
    onInputChange: <K extends keyof RunParameters>(field: K, value: RunParameters[K]) => void;
    disabled?: boolean;
}

export const SingleInputField = ({
    fieldName,
    placeholder,
    label,
    value,
    onInputChange,
    disabled
}: SingleInputFieldProps) => {
    const [inputValue, setInputValue] = useState("");
    const inputId = useId();
    const hasValue = value && value.trim() !== "";

    const setValue = () => {
        if (inputValue.trim()) {
            onInputChange(fieldName, inputValue.trim() as unknown as RunParameters[typeof fieldName]);
            setInputValue("");
        }
    };

    const clearValue = () => {
        onInputChange(fieldName, "" as unknown as RunParameters[typeof fieldName]);
    };

    return (
        <div className="space-y-3">
            <Label htmlFor={inputId} className="text-[var(--ink)] text-sm font-semibold">{label}</Label>
            {!hasValue ? (
                <div className="flex gap-2">
                    <Input
                        id={inputId}
                        type="text"
                        placeholder={placeholder}
                        className="elegant-input"
                        value={inputValue}
                        onChange={(e) => setInputValue(e.target.value)}
                        onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), setValue())}
                        disabled={disabled}
                    />
                    <Button
                        onClick={setValue}
                        disabled={disabled || !inputValue.trim()}
                        className="elegant-button shrink-0"
                    >
                        Set
                    </Button>
                </div>
            ) : (
                <div className="flex flex-wrap gap-2">
                    <div className={`bg-[var(--navy)] text-white rounded-md px-3 py-1.5 flex items-center gap-2 text-sm ${disabled ? 'opacity-50 pointer-events-none' : ''}`}>
                        <span>{value}</span>
                        <button
                            type="button"
                            className="text-white/80 hover:text-white transition-colors rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gold)]"
                            onClick={clearValue}
                            disabled={disabled}
                            aria-label={`Clear ${label.toLowerCase()}`}
                        >
                            ×
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
};
