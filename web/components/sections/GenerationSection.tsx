"use client"

import * as React from "react"
import { Check, ChevronsUpDown } from "lucide-react"
import { cn } from "@/lib/utils"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import { Button } from "@/components/ui/button"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import {
    Command,
    CommandEmpty,
    CommandGroup,
    CommandInput,
    CommandItem,
    CommandList,
} from "@/components/ui/command"
import {
    Popover,
    PopoverContent,
    PopoverTrigger,
} from "@/components/ui/popover"

import { PromptPreview } from "@/components/PromptPreview"
import { ApiKeySettings } from "@/components/ApiKeySettings"
import { useSynthline } from "@/context/SynthlineContext"
import { RequiredLabel } from "@/components/RequiredLabel"

// Retry budget r of the Alignment Verifier (AlignmentVerifier.RETRY_BUDGET in the SDK).
const AV_RETRY_BUDGET = 3

export function GenerationSection() {
    const {
        parameters,
        setParameter,
        isGenerating,
        isOptimizingPrompts,
        progress,
        status,
        optimizationSuccess,
        handleOptimizePrompts,
        currentPrompt,
        initialPrompts,
        optimizedPrompts,
        revisedPrompts,
        currentPromptIndex,
        arePromptsOptimized,
        setCurrentPromptIndex,
        availableModels,
        loadingModels,
        apiKeys
    } = useSynthline()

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

    // Helper to get group heading with key status badge (only show when key is missing)
    const getGroupHeading = (label: string) => {
        if (label.includes('OpenAI') && !apiKeys.openai) {
            return (
                <span className="flex items-center gap-2">
                    {label}
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-[var(--error-tint)] text-[var(--error)]">
                        Key required
                    </span>
                </span>
            );
        }
        if (label.includes('OpenRouter') && !apiKeys.openrouter) {
            return (
                <span className="flex items-center gap-2">
                    {label}
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-[var(--error-tint)] text-[var(--error)]">
                        Key required
                    </span>
                </span>
            );
        }
        return label;
    };

    return (
        <section className="space-y-4">
            <div className="flex justify-between items-center">
                <h2 className="section-heading">Generation</h2>
                <ApiKeySettings />
            </div>
            <p className="section-lead -mt-2">
                Instantiate prompts, optimize prompts with PACE (optional), generate texts, and verify alignment with the AV (optional).
            </p>

            <div className="elegant-card p-6">
                <Label className="text-[var(--ink)] mb-4 block text-base font-semibold">
                    <RequiredLabel required>Generator (LLM)</RequiredLabel>
                </Label>

                <div className="mb-6">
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
                                    {availableModels.map((group, index) => {
                                        if (group.label.includes("Models via")) {
                                            return (
                                                <CommandGroup key={index} heading={getGroupHeading(group.label)} className="text-[var(--ink-muted)]">
                                                    {!searchValue ? (
                                                        <CommandItem disabled className="hidden" value="placeholder">placeholder</CommandItem>
                                                    ) : (
                                                        group.items.map((option) => (
                                                            <CommandItem
                                                                key={option.value}
                                                                value={option.label}
                                                                onSelect={() => {
                                                                    setParameter('llm', option.value);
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
                                            );
                                        }

                                        return (
                                            <CommandGroup key={index} heading={getGroupHeading(group.label)} className="text-[var(--ink-muted)]">
                                                {group.items.map((option) => (
                                                    <CommandItem
                                                        key={option.value}
                                                        value={option.label}
                                                        onSelect={() => {
                                                            setParameter('llm', option.value);
                                                            setOpen(false);
                                                        }}
                                                        className="cursor-pointer text-[var(--ink)] aria-selected:bg-[var(--navy)] aria-selected:text-white"
                                                    >
                                                        <Check className={cn("mr-2 h-4 w-4", parameters.llm === option.value ? "opacity-100" : "opacity-0")} />
                                                        {option.label}
                                                    </CommandItem>
                                                ))}
                                            </CommandGroup>
                                        );
                                    })}
                                </CommandList>
                            </Command>
                        </PopoverContent>
                    </Popover>
                    <p className="field-help mt-2">
                        Synthline requires strict JSON Schema structured outputs.
                    </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div>
                        <div className="flex justify-between mb-2">
                            <Label className="text-[var(--ink)] text-sm font-medium">Temperature</Label>
                            <span className="text-[var(--ink-muted)] text-sm tabular-nums">{parameters.temperature.toFixed(1)}</span>
                        </div>
                        <Slider
                            value={[parameters.temperature]}
                            onValueChange={(values) => setParameter('temperature', values[0])}
                            max={2}
                            step={0.1}
                            className="py-2"
                            disabled={isBusy}
                            aria-label="Temperature"
                        />
                        <p className="field-help mt-1.5">Sampling temperature (0 = deterministic, 2 = most random)</p>
                    </div>

                    <div>
                        <div className="flex justify-between mb-2">
                            <Label className="text-[var(--ink)] text-sm font-medium">Top-p</Label>
                            <span className="text-[var(--ink-muted)] text-sm tabular-nums">{parameters.top_p.toFixed(1)}</span>
                        </div>
                        <Slider
                            value={[parameters.top_p]}
                            onValueChange={(values) => setParameter('top_p', values[0])}
                            max={1}
                            step={0.1}
                            className="py-2"
                            disabled={isBusy}
                            aria-label="Top-p"
                        />
                        <p className="field-help mt-1.5">Nucleus sampling (1 = no truncation)</p>
                    </div>
                </div>
            </div>

            <div className="elegant-card p-6">
                <Label id="prompts-heading" className="text-[var(--ink)] mb-4 block text-base font-semibold">Prompts</Label>
                <div className="space-y-6">
                    <div>
                        <Label htmlFor="samples-per-prompt" className="text-[var(--ink)] text-sm font-medium">
                            Samples per prompt (<i className="font-serif">n</i>)
                        </Label>
                        <Input
                            id="samples-per-prompt"
                            type="number"
                            className="elegant-input mt-2"
                            value={parameters.samples_per_prompt}
                            onChange={(e) => setParameter('samples_per_prompt', Math.max(1, Number(e.target.value)))}
                            min={1}
                            required
                            disabled={isBusy}
                        />
                        <p className="field-help mt-1.5">Texts requested in one call (multi-sample prompting).</p>
                    </div>

                    <RadioGroup
                        value={parameters.optimize_prompts ? "optimized" : "initial"}
                        onValueChange={(value) => setParameter('optimize_prompts', value === "optimized")}
                        className="space-y-2"
                        disabled={isBusy}
                        aria-labelledby="prompts-heading"
                    >
                        <div className="flex items-center space-x-2">
                            <RadioGroupItem value="initial" id="prompts-initial" />
                            <Label htmlFor="prompts-initial" className="text-[var(--ink)]">Initial prompts</Label>
                        </div>
                        <div className="flex items-center space-x-2">
                            <RadioGroupItem value="optimized" id="prompts-optimized" />
                            <Label htmlFor="prompts-optimized" className="text-[var(--ink)]">Optimize prompts with PACE</Label>
                        </div>
                    </RadioGroup>

                    {parameters.optimize_prompts && (
                        <div className="optional-mechanism p-5 space-y-4">
                            <div className="flex items-baseline gap-3">
                                <span className="text-[var(--ink)] text-base font-semibold">PACE</span>
                                <span className="optional-badge">Optional</span>
                            </div>

                            <div>
                                <div className="flex justify-between mb-2">
                                    <Label className="text-[var(--ink)] text-sm font-medium">PACE iterations</Label>
                                    <span className="text-[var(--ink-muted)] text-sm tabular-nums">{parameters.pace_iterations}</span>
                                </div>
                                <Slider
                                    value={[parameters.pace_iterations]}
                                    onValueChange={(values) => setParameter('pace_iterations', values[0])}
                                    min={1}
                                    max={10}
                                    step={1}
                                    className="py-2"
                                    disabled={isBusy}
                                    aria-label="PACE iterations"
                                />
                            </div>

                            <div>
                                <div className="flex justify-between mb-2">
                                    <Label className="text-[var(--ink)] text-sm font-medium">Actor and Critic calls per iteration</Label>
                                    <span className="text-[var(--ink-muted)] text-sm tabular-nums">{parameters.pace_actor_critic_calls}</span>
                                </div>
                                <Slider
                                    value={[parameters.pace_actor_critic_calls]}
                                    onValueChange={(values) => setParameter('pace_actor_critic_calls', values[0])}
                                    min={1}
                                    max={10}
                                    step={1}
                                    className="py-2"
                                    disabled={isBusy}
                                    aria-label="Actor and Critic calls per iteration"
                                />
                            </div>

                            <div>
                                <div className="flex justify-between mb-2">
                                    <Label className="text-[var(--ink)] text-sm font-medium">Candidates per iteration</Label>
                                    <span className="text-[var(--ink-muted)] text-sm tabular-nums">{parameters.pace_candidates}</span>
                                </div>
                                <Slider
                                    value={[parameters.pace_candidates]}
                                    onValueChange={(values) => setParameter('pace_candidates', values[0])}
                                    min={1}
                                    max={10}
                                    step={1}
                                    className="py-2"
                                    disabled={isBusy}
                                    aria-label="Candidates per iteration"
                                />
                            </div>

                            <div>
                                <div className="flex justify-between mb-2">
                                    <Label className="text-[var(--ink)] text-sm font-medium">Weight <i className="font-serif">α</i></Label>
                                    <span className="text-[var(--ink-muted)] text-sm tabular-nums">{parameters.pace_alpha.toFixed(1)}</span>
                                </div>
                                <Slider
                                    value={[parameters.pace_alpha]}
                                    onValueChange={(values) => setParameter('pace_alpha', values[0])}
                                    min={0}
                                    max={1}
                                    step={0.1}
                                    className="py-2"
                                    disabled={isBusy}
                                    aria-label="Weight alpha"
                                />
                                <p className="field-help mt-1.5">Score(B) = α·Align(B) + (1 − α)·Div(B)</p>
                            </div>

                            <Button
                                onClick={handleOptimizePrompts}
                                disabled={isBusy || !parameters.llm}
                                className="elegant-button w-full"
                            >
                                {isOptimizingPrompts ? "Optimizing prompts…" : "Optimize prompts"}
                            </Button>

                            {isOptimizingPrompts && (
                                <div className="space-y-2" aria-live="polite">
                                    <div className="flex items-center justify-between gap-4">
                                        <span className="text-sm text-[var(--ink-muted)] truncate">{status || "Optimizing prompts"}</span>
                                        <span className="text-sm font-medium text-[var(--ink-muted)] whitespace-nowrap">{Math.round(progress)}%</span>
                                    </div>
                                    <div className="h-2 bg-[var(--pale)] rounded-full overflow-hidden">
                                        <div className="h-full bg-[var(--gold)] rounded-full transition-all" style={{ width: `${progress}%` }} />
                                    </div>
                                </div>
                            )}

                            {optimizationSuccess && (
                                <div className="notice p-3 text-sm" role="status">
                                    {optimizationSuccess}
                                </div>
                            )}
                        </div>
                    )}

                    <PromptPreview
                        currentPrompt={currentPrompt}
                        initialPrompts={initialPrompts}
                        optimizedPrompts={optimizedPrompts}
                        revisedPrompts={revisedPrompts}
                        currentPromptIndex={currentPromptIndex}
                        setCurrentPromptIndex={setCurrentPromptIndex}
                        isGenerating={isGenerating}
                        isOptimizingPrompts={isOptimizingPrompts}
                        arePromptsOptimized={arePromptsOptimized}
                        optimizePrompts={parameters.optimize_prompts}
                    />
                </div>
            </div>

            <div className="optional-mechanism p-6">
                <div className="space-y-4">
                    <div className="space-y-1.5">
                        <div className="flex items-center justify-between gap-4">
                            <div className="flex items-baseline gap-3">
                                <Label htmlFor="verify-alignment" className="text-[var(--ink)] text-base font-semibold">Verify alignment (AV)</Label>
                                <span className="optional-badge">Optional</span>
                            </div>
                            <Switch
                                id="verify-alignment"
                                checked={parameters.verify_alignment}
                                onCheckedChange={(checked) => setParameter('verify_alignment', checked)}
                                disabled={isBusy}
                            />
                        </div>
                        <p className="field-help">
                            The Alignment Verifier verifies, with an NLI model, that each text expresses its request; rejected texts are regenerated from the same request, up to the retry budget <i className="font-serif">r</i> = {AV_RETRY_BUDGET}.
                        </p>
                    </div>

                    {parameters.verify_alignment && (
                        <div className="pt-1">
                            <div className="flex justify-between mb-2">
                                <Label className="text-[var(--ink)] text-sm font-medium">Threshold <i className="font-serif">τ</i></Label>
                                <span className="text-[var(--ink-muted)] text-sm tabular-nums">{parameters.verify_threshold.toFixed(2)}</span>
                            </div>
                            <Slider
                                value={[parameters.verify_threshold]}
                                onValueChange={(values) => setParameter('verify_threshold', values[0])}
                                min={0}
                                max={1}
                                step={0.05}
                                className="py-2"
                                disabled={isBusy}
                                aria-label="Threshold tau"
                            />
                            <p className="field-help mt-1.5">
                                A text is accepted if its entailment score reaches <i className="font-serif">τ</i>.
                            </p>
                        </div>
                    )}
                </div>
            </div>

            <div className="elegant-card p-6">
                <div className="space-y-2">
                    <Label htmlFor="target-texts" className="text-[var(--ink)] text-base font-semibold">
                        Target number of texts (<i className="font-serif">N<sub>y</sub></i>)
                    </Label>
                    <Input
                        id="target-texts"
                        type="number"
                        value={parameters.target_texts}
                        onChange={(e) => setParameter('target_texts', parseInt(e.target.value) || 0)}
                        className="elegant-input w-full text-left pl-3"
                        min={1}
                        disabled={isBusy}
                    />
                    <p className="field-help">
                        Texts requested for this label, spread over its valid configurations.
                    </p>
                </div>
            </div>
        </section>
    );
}
