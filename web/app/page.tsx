import Link from "next/link";
import { DomainModel } from "@/components/example/DomainModel";
import { RecordedRun } from "@/components/example/RecordedRun";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { example } from "@/lib/example";
import { readable } from "@/lib/readable";

const { optimizedPrompts, result } = example;
const model = result.metadata.llm.split("/").pop();
// The shortest text fits next to the title.
const sample = [...result.texts].sort((a, b) => String(a.Text).length - String(b.Text).length)[0];

export default function ExamplePage() {
    return (
        <>
            <SiteHeader current="/">
                <div className="grid items-center gap-x-16 gap-y-12 pb-20 pt-10 md:pb-24 md:pt-14 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
                    <div>
                        <h1 className="max-w-3xl text-balance font-serif text-4xl font-medium leading-[1.08] tracking-tight md:text-6xl">
                            Synthetic data from expert knowledge
                        </h1>
                        <p className="mt-5 max-w-2xl text-lg leading-relaxed text-white/80">
                            Synthline generates labeled texts from a model of the domain. Follow a recorded example, from the domain model to the data, or generate your own.
                        </p>
                        <div className="mt-8 flex flex-wrap gap-3">
                            <a href="#domain" className="hero-button">Explore the example</a>
                            <Link href="/generate" className="hero-button outlined">Generate your own</Link>
                        </div>
                    </div>
                    <figure className="sample-card">
                        <figcaption className="field-help">One of the {result.texts.length} generated texts</figcaption>
                        <blockquote className="mt-3 font-serif text-xl leading-snug md:text-2xl">{String(sample.Text)}</blockquote>
                        <p className="mt-5 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-[var(--ink-muted)]">
                            <span className="rounded-full bg-[var(--navy)] px-3 py-1 font-semibold text-white">{String(sample.Label)}</span>
                            {[sample.StakeholderViewpoint, sample.Context, sample.AbstractionLevel].map((value) => readable(String(value))).join(" · ")}
                        </p>
                    </figure>
                </div>
            </SiteHeader>

            <main className="page-width space-y-20 py-20">
                <section id="domain" className="grid scroll-mt-10 gap-x-16 gap-y-8 lg:grid-cols-2" aria-labelledby="domain-heading">
                    <div>
                        <h2 id="domain-heading" className="section-heading large">The domain: Requirements Engineering</h2>
                        <p className="mt-4 text-lg leading-relaxed text-[var(--ink-muted)]">
                            Before a system is built, requirements state what it must do and how well it must do it. They are written in natural language, and engineers sort them into classes.
                        </p>
                    </div>
                    <div className="self-center border-l-2 border-[var(--gold)] pl-6">
                        <p className="field-help">Class to generate</p>
                        <p className="mt-1 font-serif text-3xl leading-tight text-[var(--navy)]">{String(sample.Label)}</p>
                        <p className="mt-2 leading-relaxed text-[var(--ink-muted)]">Requirements about ease of use, learnability and accessibility.</p>
                    </div>
                </section>

                <section aria-labelledby="model-heading">
                    <h2 id="model-heading" className="section-heading large">The domain model</h2>
                    <p className="section-lead mb-8">
                        An expert describes a requirement with a feature model: its attributes, their values and the rules between them. A glossary defines the values. Select one to read its definition.
                    </p>
                    <DomainModel />
                    <p className="field-help mt-4">
                        The model and its glossary draw on ISO/IEC 25010, the IREB handbook and the EARS templates.
                    </p>
                </section>

                <section aria-labelledby="run-heading">
                    <h2 id="run-heading" className="section-heading large">From the model to the texts</h2>
                    <p className="section-lead mb-8">
                        The chosen values combine into {optimizedPrompts.length} valid configurations. Each one has its own prompt and its own texts, recorded here with {model}.
                    </p>
                    <RecordedRun />
                </section>

                <section className="closing-card" aria-labelledby="own-heading">
                    <div>
                        <h2 id="own-heading" className="font-serif text-3xl font-medium">Generate your own texts</h2>
                        <p className="mt-2 max-w-xl text-white/80">Change the class and the values, or bring the model of another domain. You need an OpenRouter or OpenAI API key.</p>
                    </div>
                    <Link href="/generate" className="hero-button">Open the generator</Link>
                </section>
            </main>
            <SiteFooter />
        </>
    );
}
