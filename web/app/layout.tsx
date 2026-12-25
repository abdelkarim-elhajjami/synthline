import type React from "react"
import type { Metadata, Viewport } from "next"
import "./globals.css"

export const metadata: Metadata = {
  metadataBase: new URL("https://abdelkarim-elhajjami-synthline.hf.space"),
  title: "Synthline — synthetic data from expert knowledge",
  description:
    "Choose what the data should cover. Synthline builds the prompts, generates labeled texts with an LLM and verifies each text against its request.",
  twitter: { card: "summary_large_image" },
}

export const viewport: Viewport = {
  themeColor: "#00386E",
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        {children}
      </body>
    </html>
  )
}
