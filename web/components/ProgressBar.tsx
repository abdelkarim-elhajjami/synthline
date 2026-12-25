export function ProgressBar({ status, progress }: { status: string; progress: number }) {
    return (
        <div className="space-y-2" aria-live="polite">
            <div className="flex items-center justify-between gap-4 text-sm text-[var(--ink-muted)]">
                <span className="truncate">{status}</span>
                <span className="font-medium tabular-nums">{Math.round(progress)}%</span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-[var(--pale)]">
                <div
                    className="h-full rounded-full bg-[var(--gold)] transition-all duration-300"
                    style={{ width: `${progress}%` }}
                />
            </div>
        </div>
    );
}
