"use client"

import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Slider } from "@/components/ui/slider"
import { Switch } from "@/components/ui/switch"
import { Button } from "@/components/ui/button"
import { ApiKeySettings } from "@/components/ApiKeySettings"
import { ModelPicker } from "@/components/ModelPicker"
import { useSynthline } from "@/context/SynthlineContext"
import { RunParameters } from "@/app/types"

type NumberParameter = {
    [K in keyof RunParameters]-?: RunParameters[K] extends number ? K : never
}[keyof RunParameters]

interface SettingProps {
    name: NumberParameter
    label: string
    min: number
    max: number
    step: number
    help?: string
}

function SliderSetting({ name, label, min, max, step, help }: SettingProps) {
    const { parameters, setParameter, isGenerating, isOptimizingPrompts } = useSynthline()
    const value = parameters[name]
    const decimals = (String(step).split(".")[1] ?? "").length

    return (
        <div>
            <div className="flex justify-between text-sm">
                <span className="font-medium">{label}</span>
                <span className="tabular-nums text-[var(--ink-muted)]">{value.toFixed(decimals)}</span>
            </div>
            <Slider
                value={[value]}
                onValueChange={([next]) => setParameter(name, next)}
                min={min}
                max={max}
                step={step}
                className="py-3"
                disabled={isGenerating || isOptimizingPrompts}
                aria-label={label}
            />
            {help && <p className="field-help">{help}</p>}
        </div>
    )
}

function CountSetting({ name, label, help }: { name: "target_texts" | "samples_per_prompt"; label: string; help: string }) {
    const { parameters, setParameter, isGenerating, isOptimizingPrompts } = useSynthline()

    return (
        <div className="space-y-2">
            <Label htmlFor={name} className="field-label">{label}</Label>
            <Input
                id={name}
                type="number"
                min={1}
                className="elegant-input"
                value={parameters[name]}
                onChange={(e) => setParameter(name, Math.max(1, Math.round(Number(e.target.value))))}
                disabled={isGenerating || isOptimizingPrompts}
            />
            <p className="field-help">{help}</p>
        </div>
    )
}

function OptionSwitch({ name, label, help }: { name: "optimize_prompts" | "verify_alignment"; label: string; help: string }) {
    const { parameters, setParameter, isGenerating, isOptimizingPrompts } = useSynthline()

    return (
        <div className="flex items-start gap-3">
            <Switch
                id={name}
                className="mt-0.5"
                checked={parameters[name]}
                onCheckedChange={(checked) => setParameter(name, checked)}
                disabled={isGenerating || isOptimizingPrompts}
            />
            <div>
                <Label htmlFor={name} className="field-label cursor-pointer">{label}</Label>
                <p className="field-help mt-1">{help}</p>
            </div>
        </div>
    )
}

/** The model, the size of the run and its options. */
export function GenerationSection() {
    const {
        parameters, apiKeys, isGenerating, isOptimizingPrompts, optimizationSuccess, initialPrompts,
        handleOptimizePrompts, handleGenerate,
    } = useSynthline()
    const isBusy = isGenerating || isOptimizingPrompts

    let missing = ""
    if (!parameters.llm) missing = "Choose a model first."
    else if (parameters.llm.startsWith("openrouter/") && !apiKeys.openrouter) missing = "Add your OpenRouter API key to use this model."
    else if (parameters.llm.startsWith("openai/") && !apiKeys.openai) missing = "Add your OpenAI API key to use this model."
    else if (initialPrompts.length === 0) missing = "Choose the values to cover first."

    return (
        <section aria-labelledby="generate-heading">
            <h2 id="generate-heading" className="section-heading">Generate new texts</h2>
            <p className="section-lead">Uses the choices above, with the model and API key of your choice.</p>

            <div className="mt-7 grid gap-x-12 gap-y-8 lg:grid-cols-3">
                <div className="space-y-2">
                    <span className="field-label block">Model</span>
                    <ModelPicker />
                    <div className="pt-1"><ApiKeySettings /></div>
                </div>

                <div className="grid grid-cols-2 gap-5">
                    <CountSetting name="target_texts" label="Texts" help="In total, spread over the configurations." />
                    <CountSetting name="samples_per_prompt" label="Texts per call" help="More per call encourages variation." />
                </div>

                <div className="space-y-5">
                    <OptionSwitch
                        name="optimize_prompts"
                        label="Optimize the prompts"
                        help="An actor-critic loop edits each prompt before the generation."
                    />
                    <OptionSwitch
                        name="verify_alignment"
                        label="Verify the texts"
                        help="Each text is checked against its request. Rejected texts are regenerated, up to 3 times."
                    />
                </div>
            </div>

            <details className="fold mt-8">
                <summary>Advanced settings</summary>
                <div className="grid gap-x-12 gap-y-6 pt-5 md:grid-cols-2 lg:grid-cols-3">
                    <SliderSetting name="temperature" label="Temperature" min={0} max={2} step={0.1} />
                    <SliderSetting name="top_p" label="Top-p" min={0} max={1} step={0.1} />
                    {parameters.verify_alignment && (
                        <SliderSetting name="verify_threshold" label="Verification threshold" min={0} max={1} step={0.05} help="Lowest score at which a text is accepted." />
                    )}
                    {parameters.optimize_prompts && (
                        <>
                            <SliderSetting name="pace_iterations" label="Optimization rounds" min={1} max={10} step={1} />
                            <SliderSetting name="pace_actor_critic_calls" label="Actor and critic calls per round" min={1} max={10} step={1} />
                            <SliderSetting name="pace_candidates" label="Candidate prompts per round" min={1} max={10} step={1} />
                            <SliderSetting name="pace_alpha" label="Weight of alignment" min={0} max={1} step={0.1} help="The rest of the score goes to diversity." />
                        </>
                    )}
                </div>
            </details>

            <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-3 border-t border-[var(--line)] pt-6">
                <Button onClick={handleGenerate} disabled={isBusy || !!missing} className="elegant-button h-11 px-7 text-base">
                    {isGenerating ? "Generating…" : "Generate texts"}
                </Button>
                {parameters.optimize_prompts && (
                    <Button variant="outline" onClick={handleOptimizePrompts} disabled={isBusy || !!missing} className="elegant-outline h-11 px-5 text-base">
                        {isOptimizingPrompts ? "Optimizing…" : "Only optimize the prompts"}
                    </Button>
                )}
                <p className="text-sm text-[var(--ink-muted)]" role="status">{optimizationSuccess || missing}</p>
            </div>
        </section>
    )
}
