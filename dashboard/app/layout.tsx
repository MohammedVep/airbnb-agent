import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Guest support triage: held-out messages, 17 to 30 Nov 2026",
  description: "Every held-out guest message run through the triage agent: escalate or answer on its own.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
