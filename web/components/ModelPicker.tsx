"use client"

import * as React from "react"
import { Check, ChevronsUpDown } from "lucide-react"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import {
    Command,
    CommandEmpty,
    CommandGroup,
    CommandInput,
    CommandItem,
    CommandList,
} from "@/components/ui/command"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { useSynthline } from "@/context/SynthlineContext"

export function ModelPicker() {
    const { parameters, setParameter, availableModels, loadingModels, apiKeys, isGenerating, isOptimizingPrompts } = useSynthline()
    const [open, setOpen] = React.useState(false)
    const [searchValue, setSearchValue] = React.useState("")
    const isBusy = isGenerating || isOptimizingPrompts

    const selectedModelLabel = React.useMemo(() => {
        for (const group of availableModels) {
            const found = group.items.find(item => item.value === parameters.llm);
            if (found) return found.label;
        }
        return parameters.llm || "Select a model";
    }, [availableModels, parameters.llm]);

    const isKeyMissing = (label: string) =>
        (label.includes("OpenAI") && !apiKeys.openai) || (label.includes("OpenRouter") && !apiKeys.openrouter);

    return (
        <Popover open={open} onOpenChange={setOpen}>
            <PopoverTrigger asChild>
                <Button
                    variant="outline"
                    role="combobox"
                    aria-expanded={open}
                    aria-label="Generator model"
                    className="w-full justify-between elegant-input text-[var(--ink)] hover:border-[var(--navy)] hover:bg-[var(--pale)]"
                    disabled={isBusy || loadingModels}
                >
                    {loadingModels ? "Loading models…" : selectedModelLabel}
                    <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-60" />
                </Button>
            </PopoverTrigger>
            <PopoverContent className="w-[--radix-popover-trigger-width] p-0 bg-white border-[var(--line)]">
                <Command className="bg-white">
                    <CommandInput placeholder="Search models…" value={searchValue} onValueChange={setSearchValue} />
                    <CommandList>
                        <CommandEmpty>No model found.</CommandEmpty>
                        {availableModels.map((group) => (
                            <CommandGroup
                                key={group.label}
                                className="text-[var(--ink-muted)]"
                                heading={
                                    <span className="flex items-center gap-2">
                                        {group.label}
                                        {isKeyMissing(group.label) && (
                                            <span className="rounded bg-[var(--error-tint)] px-1.5 py-0.5 text-[10px] text-[var(--error)]">
                                                Key required
                                            </span>
                                        )}
                                    </span>
                                }
                            >
                                {/* The long lists of a provider only open with a search. */}
                                {group.label.includes("Models via") && !searchValue ? (
                                    <CommandItem disabled className="hidden" value="placeholder">placeholder</CommandItem>
                                ) : (
                                    group.items.map((option) => (
                                        <CommandItem
                                            key={option.value}
                                            value={option.label}
                                            onSelect={() => {
                                                setParameter("llm", option.value);
                                                setOpen(false);
                                            }}
                                            className="cursor-pointer text-[var(--ink)] aria-selected:bg-[var(--navy)] aria-selected:text-white"
                                        >
                                            <Check className={cn("mr-2 h-4 w-4", parameters.llm === option.value ? "opacity-100" : "opacity-0")} />
                                            {option.label}
                                        </CommandItem>
                                    ))
                                )}
                            </CommandGroup>
                        ))}
                    </CommandList>
                </Command>
            </PopoverContent>
        </Popover>
    );
}
