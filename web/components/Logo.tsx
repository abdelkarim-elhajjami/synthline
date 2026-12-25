/** The name of Synthline. Its S is a line from a chosen value, the circle, to a labeled text, the square. */
export function Logo() {
    return (
        <>
            <span className="sr-only">Synthline</span>
            <span aria-hidden="true">
                <svg className="logo-s" viewBox="9.5 5 45 54">
                    <path d="M47 14H25.5a9 9 0 0 0 0 18h13a9 9 0 0 1 0 18H17" fill="none" stroke="currentColor" strokeWidth="6.5" />
                    <circle cx="48" cy="14" r="6.5" fill="currentColor" />
                    <rect x="9.5" y="43.5" width="13" height="13" fill="var(--gold)" />
                </svg>
                ynthline
            </span>
        </>
    );
}
