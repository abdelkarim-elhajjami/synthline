import type React from "react"
import type { Metadata, Viewport } from "next"
import "./globals.css"

export const metadata: Metadata = {
  title: "Synthline — constraint-driven synthetic data generation for text classification",
  description:
    "Synthline generates labeled texts for text classification from a feature model: requests are structurally valid by construction, and the Alignment Verifier verifies that each text expresses its request.",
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
