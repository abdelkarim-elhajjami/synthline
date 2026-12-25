"use client"

import * as React from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { TextRow } from "@/app/types";
import { readable } from "@/lib/readable";

const PAGE_SIZE = 6;

function formatValue(value: unknown): string {
    if (Array.isArray(value)) return value.join(", ");
    return value === null || value === undefined ? "" : String(value);
}

/** The texts of the dataset, each with the values of its configuration; filtered and shown page by page. */
export function DatasetTexts({ texts }: { texts: TextRow[] }) {
    const [query, setQuery] = React.useState("");
    const [page, setPage] = React.useState(0);

    const matches = React.useMemo(() => {
        const rows = texts.map((row, index) => ({ row, index }));
        const needle = query.trim().toLowerCase();
        if (!needle) return rows;
        return rows.filter(({ row }) =>
            Object.values(row).some((value) => formatValue(value).toLowerCase().includes(needle))
        );
    }, [texts, query]);

    const pageCount = Math.max(1, Math.ceil(matches.length / PAGE_SIZE));
    const currentPage = Math.min(page, pageCount - 1);
    const first = currentPage * PAGE_SIZE;
    const visible = matches.slice(first, first + PAGE_SIZE);
    // Values shared by all the texts say nothing about one of them.
    const columns = React.useMemo(
        () => Object.keys(texts[0] ?? {}).filter((key) =>
            key !== "Text" && key !== "Label" && new Set(texts.map((row) => formatValue(row[key]))).size > 1
        ),
        [texts]
    );
    const filtering = query.trim().length > 0;

    const count = (value: number) => value.toLocaleString("en-US");
    const shown = `${count(first + 1)}–${count(first + visible.length)}`;
    const position = filtering
        ? `${count(matches.length)} of ${count(texts.length)} texts match${pageCount > 1 ? ` · ${shown} shown` : ""}`
        : `Texts ${shown} of ${count(texts.length)}`;

    return (
        <div className="space-y-3">
            {texts.length > 0 && (
                <Input
                    type="search"
                    value={query}
                    onChange={(e) => {
                        setQuery(e.target.value);
                        setPage(0);
                    }}
                    placeholder="Filter by text or value"
                    aria-label="Filter the texts by text or value"
                    className="elegant-input h-9"
                />
            )}

            {visible.length > 0 ? (
                <ul className="divide-y divide-[var(--line)]">
                    {visible.map(({ row, index }) => (
                        <li key={index} className="py-4">
                            <p className="break-words text-[15px] leading-relaxed text-[var(--ink)]">{formatValue(row.Text)}</p>
                            <p className="mt-1.5 text-xs leading-relaxed text-[var(--ink-muted)]">
                                {columns.map((key) => readable(formatValue(row[key]))).join(" · ")}
                            </p>
                        </li>
                    ))}
                </ul>
            ) : (
                <p className="py-6 text-center text-sm text-[var(--ink-muted)]">
                    {texts.length === 0 ? "No text was retained." : `No text matches “${query.trim()}”.`}
                </p>
            )}

            {(filtering || pageCount > 1) && (
                <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
                    <span className="text-[var(--ink-muted)] tabular-nums" aria-live="polite">
                        {position}
                    </span>
                    {pageCount > 1 && (
                        <div className="flex items-center gap-2">
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => setPage(Math.max(0, currentPage - 1))}
                                disabled={currentPage === 0}
                                className="elegant-outline"
                            >
                                Previous
                            </Button>
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => setPage(Math.min(pageCount - 1, currentPage + 1))}
                                disabled={currentPage === pageCount - 1}
                                className="elegant-outline"
                            >
                                Next
                            </Button>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}
