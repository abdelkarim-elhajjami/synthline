"use client"

import { ReactNode, useCallback, useEffect, useMemo, useState } from "react";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { SelectableTagGroup } from "@/components/SelectableTagGroup";
import { RequiredLabel } from "@/components/RequiredLabel";
import { CoverageSelection, FMNode, OrGroupMode } from "@/app/types";
import { useSynthline } from '@/context/SynthlineContext';

export function CoverageSelectionSection() {
    const {
        root,
        fm,
        parameters,
        setParameter,
        isGenerating,
        isOptimizingPrompts,
        loadingFM,
        getNode,
        initialPrompts,
        checkParameters,
    } = useSynthline();

    const constraints = useMemo(() => fm?.constraints ?? [], [fm]);
    const fmIndex = useMemo(() => fm?.index ?? {}, [fm]);

    const [draftInputs, setDraftInputs] = useState<Record<string, string>>({});
    const isDisabled = isGenerating || isOptimizingPrompts || loadingFM;

    const coverageSelection = parameters.coverage_selection;

    const updateCoverageSelection = useCallback((next: CoverageSelection) => {
        setParameter('coverage_selection', next);
    }, [setParameter]);

    const removeBranchSelections = useCallback((branchRootId: string, selection: CoverageSelection): CoverageSelection => {
        const prefix = `${branchRootId}.`;

        const selected_values = Object.fromEntries(
            Object.entries(selection.selected_values).filter(([key]) => key !== branchRootId && !key.startsWith(prefix))
        );
        const free_entry_values = Object.fromEntries(
            Object.entries(selection.free_entry_values).filter(([key]) => key !== branchRootId && !key.startsWith(prefix))
        );
        const or_group_mode = Object.fromEntries(
            Object.entries(selection.or_group_mode).filter(([key]) => key !== branchRootId && !key.startsWith(prefix))
        );
        const selected_features = selection.selected_features.filter(
            featureId => featureId !== branchRootId && !featureId.startsWith(prefix)
        );

        return { selected_values, free_entry_values, or_group_mode, selected_features };
    }, []);

    // --- Cross-tree constraint auto-enforcement ---

    /** Collect all feature names that are "active" in the current coverage selection. */
    const getActiveFeatureNames = useCallback((selection: CoverageSelection): Set<string> => {
        const active = new Set<string>();
        for (const [groupId, selectedIds] of Object.entries(selection.selected_values)) {
            const groupEntry = fmIndex[groupId];
            if (groupEntry) active.add(groupEntry.name);
            for (const childId of selectedIds) {
                const childEntry = fmIndex[childId];
                if (childEntry) active.add(childEntry.name);
                else active.add(childId);  // fallback to raw value
            }
        }
        for (const featureId of selection.selected_features) {
            const entry = fmIndex[featureId];
            if (entry) active.add(entry.name);
        }
        return active;
    }, [fmIndex]);

    /** Find a node ID by feature name in the index. */
    const findNodeIdByName = useCallback((name: string): string | null => {
        for (const [id, entry] of Object.entries(fmIndex)) {
            if (entry.name === name) return id;
        }
        return null;
    }, [fmIndex]);

    /**
     * Compute implied selections from `imp` cross-tree constraints.
     * Returns a map of groupId → Set<childId> that must be auto-selected.
     */
    const computeImpliedSelections = useCallback((selection: CoverageSelection): Map<string, Set<string>> => {
        const implied = new Map<string, Set<string>>();
        if (constraints.length === 0) return implied;

        const active = getActiveFeatureNames(selection);

        for (const constraint of constraints) {
            if (constraint.operator !== 'imp' || constraint.operands.length !== 2) continue;

            const antecedent = constraint.operands[0];
            const consequent = constraint.operands[1];

            // Only handle simple var→var implications for now
            if (antecedent.operator !== 'var' || consequent.operator !== 'var') continue;
            if (!antecedent.variable || !consequent.variable) continue;

            if (active.has(antecedent.variable)) {
                // Find the consequent node and its parent group
                const consequentId = findNodeIdByName(consequent.variable);
                if (!consequentId) continue;

                const consequentEntry = fmIndex[consequentId];
                if (!consequentEntry?.parent_id) continue;

                const parentEntry = fmIndex[consequentEntry.parent_id];
                if (!parentEntry) continue;

                // Only auto-select for alt/or/and groups
                if (parentEntry.node_type !== 'alt' && parentEntry.node_type !== 'or' && parentEntry.node_type !== 'and') continue;

                const groupId = consequentEntry.parent_id;
                if (!implied.has(groupId)) implied.set(groupId, new Set());
                implied.get(groupId)!.add(consequentId);
            }
        }
        return implied;
    }, [constraints, fmIndex, getActiveFeatureNames, findNodeIdByName]);

    const impliedSelections = useMemo(
        () => computeImpliedSelections(coverageSelection),
        [computeImpliedSelections, coverageSelection]
    );

    // Apply implied selections to the coverage selection when they change
    useEffect(() => {
        if (impliedSelections.size === 0) return;

        let changed = false;
        const next = {
            ...coverageSelection,
            selected_values: { ...coverageSelection.selected_values },
        };

        for (const [groupId, impliedIds] of impliedSelections) {
            const current = new Set(next.selected_values[groupId] || []);
            const parentEntry = fmIndex[groupId];
            const isAlt = parentEntry?.node_type === 'alt';

            for (const impliedId of impliedIds) {
                if (!current.has(impliedId)) {
                    if (isAlt) {
                        // For alt groups: replace entire selection
                        next.selected_values[groupId] = [impliedId];
                    } else {
                        // For or groups: add to selection
                        current.add(impliedId);
                        next.selected_values[groupId] = Array.from(current);
                    }
                    changed = true;
                }
            }
        }

        if (changed) {
            updateCoverageSelection(next);
        }
    }, [impliedSelections]); // eslint-disable-line react-hooks/exhaustive-deps

    const toggleGroupValue = useCallback((group: FMNode, childId: string) => {
        if (isDisabled) return;

        // Prevent deselecting locked values
        const groupLocked = impliedSelections.get(group.id);
        if (groupLocked?.has(childId)) return;

        const current = coverageSelection.selected_values[group.id] || [];
        const isSelected = current.includes(childId);
        let next = {
            ...coverageSelection,
            selected_values: { ...coverageSelection.selected_values },
            free_entry_values: { ...coverageSelection.free_entry_values },
            or_group_mode: { ...coverageSelection.or_group_mode },
            selected_features: [...coverageSelection.selected_features],
        };

        if (isSelected) {
            next.selected_values[group.id] = current.filter(id => id !== childId);
            next = removeBranchSelections(childId, next);
        } else {
            // Coverage selection: alt/or/and groups all allow several values in the interface.
            // The resolver then expands XOR selections into valid configurations, one value each.
            next.selected_values[group.id] = [...current, childId];
        }

        updateCoverageSelection(next);
    }, [coverageSelection, isDisabled, removeBranchSelections, updateCoverageSelection, impliedSelections]);

    const toggleOptionalFeature = useCallback((node: FMNode) => {
        if (isDisabled) return;
        const selected = coverageSelection.selected_features.includes(node.id);
        let next = {
            ...coverageSelection,
            selected_values: { ...coverageSelection.selected_values },
            free_entry_values: { ...coverageSelection.free_entry_values },
            or_group_mode: { ...coverageSelection.or_group_mode },
            selected_features: [...coverageSelection.selected_features],
        };

        if (selected) {
            next.selected_features = next.selected_features.filter(id => id !== node.id);
            next = removeBranchSelections(node.id, next);
        } else {
            next.selected_features.push(node.id);
        }
        updateCoverageSelection(next);
    }, [coverageSelection, isDisabled, removeBranchSelections, updateCoverageSelection]);

    const setGroupMode = useCallback((groupId: string, mode: OrGroupMode) => {
        if (isDisabled) return;
        updateCoverageSelection({
            ...coverageSelection,
            or_group_mode: {
                ...coverageSelection.or_group_mode,
                [groupId]: mode,
            },
        });
    }, [coverageSelection, isDisabled, updateCoverageSelection]);

    const addFreeEntryValue = useCallback((nodeId: string) => {
        if (isDisabled) return;
        const raw = (draftInputs[nodeId] || '').trim();
        if (!raw) return;

        const parts = raw
            .split(',')
            .map(p => p.trim())
            .filter(Boolean);

        if (parts.length === 0) return;

        const current = coverageSelection.free_entry_values[nodeId] || [];
        const merged = [...current, ...parts.filter(p => !current.includes(p))];

        updateCoverageSelection({
            ...coverageSelection,
            free_entry_values: {
                ...coverageSelection.free_entry_values,
                [nodeId]: merged,
            },
        });

        setDraftInputs(prev => ({ ...prev, [nodeId]: '' }));
    }, [draftInputs, coverageSelection, isDisabled, updateCoverageSelection]);

    const removeFreeEntryValue = useCallback((nodeId: string, index: number) => {
        if (isDisabled) return;
        const current = coverageSelection.free_entry_values[nodeId] || [];
        const nextValues = current.filter((_, i) => i !== index);

        updateCoverageSelection({
            ...coverageSelection,
            free_entry_values: {
                ...coverageSelection.free_entry_values,
                [nodeId]: nextValues,
            },
        });
    }, [coverageSelection, isDisabled, updateCoverageSelection]);

    const renderNode = (node: FMNode, level: number = 0): ReactNode => {
        const isFreeEntryNode = node.attributes.some(attr => attr.type.toLowerCase() === 'string');
        const indentClass = level > 0 ? `pl-4 ${level === 1 ? 'border-l-2 border-[var(--line)]' : ''}` : '';

        if (node.node_type === 'alt' || node.node_type === 'or') {
            const selected = coverageSelection.selected_values[node.id] || [];
            const options = node.children.map(child => ({ value: child.id, label: child.name }));
            const required = node.mandatory;
            const mode = coverageSelection.or_group_mode[node.id] || 'split';
            const isMissing = required && selected.length === 0 && !(impliedSelections.get(node.id)?.size);
            const locked = impliedSelections.get(node.id);
            const lockedArray = locked ? Array.from(locked) : [];

            return (
                <div key={node.id} className={`space-y-3 ${indentClass} ${isMissing ? 'bg-[var(--gold-tint)] rounded-r-md py-2 pr-2' : ''}`}>
                    <Label className="text-[var(--ink)] text-sm font-semibold">
                        <RequiredLabel required={required}>{node.name}</RequiredLabel>
                    </Label>

                    <SelectableTagGroup
                        options={options}
                        selected={selected}
                        onToggle={(value) => toggleGroupValue(node, value)}
                        disabled={isDisabled}
                        lockedValues={lockedArray}
                        ariaLabel={node.name}
                    />

                    {node.node_type === 'or' && selected.length >= 2 && (
                        <div className="flex items-center gap-2" role="group" aria-label={`Mode of the OR group ${node.name}`}>
                            <span className="text-xs text-[var(--ink-muted)]">Mode:</span>
                            <Button
                                type="button"
                                variant={mode === 'split' ? 'default' : 'outline'}
                                size="sm"
                                aria-pressed={mode === 'split'}
                                className={mode === 'split' ? 'elegant-button' : 'elegant-input text-[var(--ink)]'}
                                onClick={() => setGroupMode(node.id, 'split')}
                                disabled={isDisabled}
                            >
                                split
                            </Button>
                            <Button
                                type="button"
                                variant={mode === 'combine' ? 'default' : 'outline'}
                                size="sm"
                                aria-pressed={mode === 'combine'}
                                className={mode === 'combine' ? 'elegant-button' : 'elegant-input text-[var(--ink)]'}
                                onClick={() => setGroupMode(node.id, 'combine')}
                                disabled={isDisabled}
                            >
                                combine
                            </Button>
                        </div>
                    )}

                    {selected.map(childId => {
                        const child = getNode(childId);
                        if (!child) return null;
                        const childIsFreeEntry = child.attributes.some(attr => attr.type.toLowerCase() === 'string');
                        const childHasNestedStructure = child.children.length > 0 || childIsFreeEntry;
                        if (!childHasNestedStructure) {
                            return null;
                        }
                        return renderNode(child, level + 1);
                    })}
                </div>
            );
        }

        if (isFreeEntryNode) {
            const values = coverageSelection.free_entry_values[node.id] || [];
            const required = node.mandatory;
            const isMissing = required && values.length === 0;
            const inputId = `free-entry-${node.id}`;

            return (
                <div key={node.id} className={`space-y-3 ${indentClass} ${isMissing ? 'bg-[var(--gold-tint)] rounded-r-md py-2 pr-2' : ''}`}>
                    <Label htmlFor={inputId} className="text-[var(--ink)] text-sm font-semibold">
                        <RequiredLabel required={required}>{node.name}</RequiredLabel>
                    </Label>
                    <div className="flex gap-2">
                        <Input
                            id={inputId}
                            type="text"
                            value={draftInputs[node.id] || ''}
                            onChange={(e) => setDraftInputs(prev => ({ ...prev, [node.id]: e.target.value }))}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter') {
                                    e.preventDefault();
                                    addFreeEntryValue(node.id);
                                }
                            }}
                            placeholder={`${node.name} values, separated by commas`}
                            className="elegant-input"
                            disabled={isDisabled}
                        />
                        <Button
                            type="button"
                            onClick={() => addFreeEntryValue(node.id)}
                            disabled={isDisabled || !(draftInputs[node.id] || '').trim()}
                            className="elegant-button shrink-0"
                        >
                            Add
                        </Button>
                    </div>
                    {values.length > 0 && (
                        <div className="flex flex-wrap gap-2">
                            {values.map((value, idx) => (
                                <div
                                    key={`${node.id}-${value}-${idx}`}
                                    className={`bg-[var(--navy)] text-white rounded-md px-3 py-1.5 flex items-center gap-2 text-sm ${isDisabled ? 'opacity-50 pointer-events-none' : ''}`}
                                >
                                    <span>{value}</span>
                                    <button
                                        type="button"
                                        className="text-white/80 hover:text-white transition-colors rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gold)]"
                                        onClick={() => removeFreeEntryValue(node.id, idx)}
                                        disabled={isDisabled}
                                        aria-label={`Remove ${value}`}
                                    >
                                        ×
                                    </button>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            );
        }

        if (node.node_type === 'feature' && !node.children.length && !node.mandatory) {
            const selected = coverageSelection.selected_features.includes(node.id);
            return (
                <div key={node.id} className={`space-y-2 ${indentClass}`}>
                    <Label className="text-[var(--ink)] text-sm font-semibold">{node.name}</Label>
                    <SelectableTagGroup
                        options={[{ value: node.id, label: node.name }]}
                        selected={selected ? [node.id] : []}
                        onToggle={() => toggleOptionalFeature(node)}
                        disabled={isDisabled}
                        ariaLabel={node.name}
                    />
                </div>
            );
        }

        if (node.node_type === 'and' && node.children.length > 0 &&
            node.children.every(child =>
                child.node_type === 'feature' &&
                child.children.length === 0 &&
                !child.attributes.some(attr => attr.type.toLowerCase() === 'string')
            )) {
            const selected = coverageSelection.selected_values[node.id] || [];
            const options = node.children.map(child => ({ value: child.id, label: child.name }));
            const locked = impliedSelections.get(node.id);
            const lockedArray = locked ? Array.from(locked) : [];

            return (
                <div key={node.id} className={`space-y-3 ${indentClass}`}>
                    <Label className="text-[var(--ink)] text-sm font-semibold">
                        {node.name}
                    </Label>
                    <SelectableTagGroup
                        options={options}
                        selected={selected}
                        onToggle={(value) => toggleGroupValue(node, value)}
                        disabled={isDisabled}
                        lockedValues={lockedArray}
                        ariaLabel={node.name}
                    />
                </div>
            );
        }

        const visibleChildren = node.children;
        if (visibleChildren.length === 0) {
            return null;
        }

        return (
            <div key={node.id} className={`space-y-4 ${indentClass}`}>
                {visibleChildren.map(child => renderNode(child, level + 1))}
            </div>
        );
    };

    if (loadingFM) {
        return <div className="p-6 text-center text-sm text-[var(--ink-muted)]">Loading the feature model…</div>;
    }

    if (!root) {
        return (
            <div className="p-6 text-center text-sm text-[var(--error)]">
                No feature model loaded. Upload one above.
            </div>
        );
    }

    // The first child of the root names the target data type; its children are the FM-derived attributes.
    const dataTypeNode = root.children[0];
    const displayNode = dataTypeNode || root;

    // One initial prompt per generation request, hence per valid configuration.
    const configurationCount = initialPrompts.length;

    return (
        <section className="space-y-3">
            <h2 className="section-heading">Coverage selection</h2>
            <p className="section-lead">
                Several values per group are allowed; the resolver derives the valid configurations.
            </p>
            <div className="elegant-card p-6">
                <fieldset
                    disabled={isDisabled}
                    className="space-y-6"
                    aria-label={`Values to cover for each feature of ${displayNode.name}`}
                >
                    {displayNode.children.map(child => renderNode(child))}
                </fieldset>

                <div
                    className="sticky bottom-0 z-10 -mx-6 -mb-6 mt-6 flex flex-wrap items-baseline gap-x-2 gap-y-1 rounded-b-[var(--radius)] border-t border-[var(--line)] bg-white px-6 py-3"
                    aria-live="polite"
                >
                    {configurationCount > 0 ? (
                        <>
                            <span className="font-serif text-2xl font-semibold leading-none text-[var(--navy)] tabular-nums">
                                {configurationCount.toLocaleString("en-US")}
                            </span>
                            <span className="text-sm font-medium text-[var(--ink)]">
                                valid configuration{configurationCount === 1 ? "" : "s"}
                            </span>
                            <span className="field-help">
                                · one generation request each
                            </span>
                        </>
                    ) : (
                        <span className="field-help">
                            {checkParameters() || "Select the values to cover; the valid configurations appear here."}
                        </span>
                    )}
                </div>
            </div>
        </section>
    );
}
