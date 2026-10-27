import { ReactNode } from "react";

interface RequiredLabelProps {
    children: ReactNode;
    required?: boolean;
    className?: string;
    indicatorClassName?: string;
}

export const RequiredLabel = ({ children, required, className, indicatorClassName }: RequiredLabelProps) => {
    if (!required) return <>{children}</>;

    return (
        <span className={`flex items-center gap-1 ${className || ''}`}>
            {children}
            <span className={indicatorClassName || "text-[var(--error)] font-bold"} aria-hidden="true">*</span>
            <span className="sr-only">(required)</span>
        </span>
    );
};
