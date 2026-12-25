import type { Metadata } from "next";
import { ReactNode } from "react";

export const metadata: Metadata = {
    title: "Generate — Synthline",
    description: "Choose what the data should cover, then generate and verify labeled texts with your own API key.",
};

export default function GenerateLayout({ children }: { children: ReactNode }) {
    return children;
}
