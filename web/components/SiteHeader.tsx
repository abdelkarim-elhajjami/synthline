import Link from "next/link";
import { ReactNode } from "react";
import { Logo } from "@/components/Logo";
import { cn } from "@/lib/utils";

const PAGES = [
    { title: "Example", href: "/" },
    { title: "Generate", href: "/generate" },
];

const LINKS = [
    { title: "GitHub", href: "https://github.com/abdelkarim-elhajjami/synthline" },
    { title: "Python SDK", href: "https://pypi.org/project/synthline/" },
    { title: "Paper", href: "https://arxiv.org/abs/2505.03265" },
];

/** The navigation and the introduction of a page, on the navy band. */
export function SiteHeader({ current, children }: { current: string; children: ReactNode }) {
    return (
        <header className="hero">
            <div className="page-width">
                <nav className="flex flex-wrap items-center gap-x-8 gap-y-3 py-6" aria-label="Main">
                    <Link href="/" className="font-serif text-[1.75rem] font-semibold leading-none">
                        <Logo />
                    </Link>
                    <div className="flex gap-5">
                        {PAGES.map(({ title, href }) => (
                            <Link
                                key={href}
                                href={href}
                                aria-current={href === current ? "page" : undefined}
                                className={cn("hero-link font-semibold", href === current && "current")}
                            >
                                {title}
                            </Link>
                        ))}
                    </div>
                    <div className="flex gap-5 text-sm sm:ml-auto sm:gap-7">
                        {LINKS.map(({ title, href }) => (
                            <a key={href} href={href} target="_blank" rel="noreferrer" className="hero-link">{title}</a>
                        ))}
                    </div>
                </nav>
                {children}
            </div>
        </header>
    );
}
