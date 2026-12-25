"use client"

import { useState } from "react";
import { FMConstraint, FMNode } from "@/app/types";
import { example } from "@/lib/example";
import { readable } from "@/lib/readable";
import { cn } from "@/lib/utils";

const { selected_values, free_entry_values } = example.parameters.coverage_selection;

const isFreeEntry = (node: FMNode) => node.attributes.length > 0;
const isGroup = (node: FMNode) => node.node_type === "alt" || node.node_type === "or";

/** The attributes of the text: the groups and the free entries under the root. */
function attributesOf(node: FMNode): FMNode[] {
    return node.children.flatMap((child) => (isGroup(child) || isFreeEntry(child) ? [child] : attributesOf(child)));
}

/** The values under a value; the groups in between only organize them. */
function subvaluesOf(node: FMNode): FMNode[] {
    if (isGroup(node)) return node.children;
    return node.children.flatMap((child) => (isGroup(child) ? child.children : [child]));
}

function describeRule({ operator, operands }: FMConstraint): string | null {
    const [left, right] = operands.map((operand) => operand.variable);
    return operator === "imp" && left && right ? `${readable(left)} requires ${readable(right)}` : null;
}

const attributes = attributesOf(example.fm.root);
const rules = example.fm.constraints.map(describeRule).filter((rule) => rule !== null);
const initialAttribute = attributes.find(({ name }) => name === "Context") ?? attributes[0];

interface Inspected {
    attribute: FMNode;
    /** The path of values, from the value of the attribute to the inspected one. */
    path: FMNode[];
    /** The text typed for a free entry. */
    entry?: string;
}

/** The feature model as a tree of attributes and values, next to the glossary. */
export function DomainModel() {
    const [inspected, setInspected] = useState<Inspected>({
        attribute: initialAttribute,
        path: initialAttribute.children.slice(0, 1),
    });
    const { attribute, path, entry } = inspected;
    const value = path[path.length - 1];
    const definition = value && example.glossary[value.name];
    const subvalues = value ? subvaluesOf(value) : [];

    return (
        <div className="workspace lg:grid lg:grid-cols-[minmax(0,8fr)_minmax(0,5fr)]">
            <div className="p-6 md:p-9">
                <p className="font-serif text-2xl text-[var(--navy)]">Requirement</p>
                <ul className="tree">
                    {attributes.map((node) => {
                        const freeEntry = isFreeEntry(node);
                        const covered = selected_values[node.id] ?? [];
                        return (
                            <li key={node.id} className="tree-branch">
                                <p className="field-label">
                                    {readable(node.name)}
                                    {freeEntry && <span className="ml-2 font-normal text-[var(--ink-muted)]">free text</span>}
                                </p>
                                <div className="mt-2 flex flex-wrap gap-1.5">
                                    {freeEntry
                                        ? (free_entry_values[node.id] ?? []).map((text) => (
                                            <ValueButton
                                                key={text}
                                                title={text}
                                                covered
                                                inspected={attribute === node && entry === text}
                                                onClick={() => setInspected({ attribute: node, path: [], entry: text })}
                                            />
                                        ))
                                        : node.children.map((child) => (
                                            <ValueButton
                                                key={child.id}
                                                title={readable(child.name)}
                                                covered={covered.includes(child.id)}
                                                inspected={path[0] === child}
                                                onClick={() => setInspected({ attribute: node, path: [child] })}
                                            />
                                        ))}
                                </div>
                            </li>
                        );
                    })}
                </ul>
                <p className="field-help mt-7 flex flex-wrap gap-x-6 gap-y-2">
                    <span className="flex items-center gap-2"><span className="h-3 w-5 rounded-full bg-[var(--navy)]" />Used in the example</span>
                    {rules.map((rule) => <span key={rule}>Rule: {rule}</span>)}
                </p>
            </div>

            <aside className="glossary p-6 md:p-9" aria-label="Glossary" aria-live="polite">
                <div className="lg:sticky lg:top-9">
                    <p className="field-help">
                        {[readable(attribute.name), ...path.slice(0, -1).map((node) => readable(node.name))].join(" › ")}
                    </p>
                    <h3 className="mt-1 font-serif text-3xl text-[var(--navy)]">{entry ?? readable(value.name)}</h3>
                    <p className="mt-4 leading-relaxed">
                        {entry
                            ? "The expert types this value. The model accepts any text here."
                            : definition ?? "This value has no definition in the glossary. Its name is used alone in the prompts."}
                    </p>
                    {definition && <p className="field-help mt-3">Glossary definition, added to the prompts that use this value.</p>}
                    {subvalues.length > 0 && (
                        <div className="mt-6">
                            <p className="field-label">More specific values</p>
                            <div className="mt-2 flex flex-wrap gap-1.5">
                                {subvalues.map((child) => (
                                    <ValueButton
                                        key={child.id}
                                        title={readable(child.name)}
                                        onClick={() => setInspected({ attribute, path: [...path, child] })}
                                    />
                                ))}
                            </div>
                        </div>
                    )}
                    {path.length > 1 && (
                        <button type="button" className="text-link mt-6 text-sm" onClick={() => setInspected({ attribute, path: path.slice(0, -1) })}>
                            Back to {readable(path[path.length - 2].name)}
                        </button>
                    )}
                </div>
            </aside>
        </div>
    );
}

interface ValueButtonProps {
    title: string;
    covered?: boolean;
    inspected?: boolean;
    onClick: () => void;
}

function ValueButton({ title, covered = false, inspected = false, onClick }: ValueButtonProps) {
    return (
        <button
            type="button"
            aria-pressed={inspected}
            onClick={onClick}
            className={cn("elegant-tag px-3 py-1.5 text-sm", covered && "selected", inspected && "inspected")}
        >
            {title}
        </button>
    );
}
