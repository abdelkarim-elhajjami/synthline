interface Option {
    value: string;
    label: string;
}

interface SelectableTagGroupProps {
    options: Option[];
    selected: string | string[];
    onToggle: (value: string) => void;
    disabled?: boolean;
    className?: string;
    lockedValues?: string[];
    ariaLabel?: string;
}

export function SelectableTagGroup({
    options,
    selected,
    onToggle,
    disabled = false,
    className = "",
    lockedValues = [],
    ariaLabel,
}: SelectableTagGroupProps) {
    const selectedArray = Array.isArray(selected) ? selected : (selected ? [selected] : []);

    return (
        <div className={`flex flex-wrap gap-2 ${className}`} role="group" aria-label={ariaLabel}>
            {options.map((item) => {
                const isLocked = lockedValues.includes(item.value);
                const isSelected = isLocked || selectedArray.includes(item.value);
                return (
                    <button
                        type="button"
                        key={item.value}
                        aria-pressed={isSelected}
                        title={isLocked ? "Required by a cross-tree constraint" : undefined}
                        className={`elegant-tag px-4 py-2 text-sm ${isSelected ? 'selected' : ''} ${isLocked ? 'cursor-default' : 'cursor-pointer'} ${disabled ? 'opacity-50 pointer-events-none' : ''}`}
                        onClick={() => !disabled && !isLocked && onToggle(item.value)}
                        disabled={disabled}
                    >
                        {item.label}
                    </button>
                );
            })}
        </div>
    );
}
