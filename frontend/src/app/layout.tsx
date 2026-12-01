import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SaaSquatch Leads Workspace",
  description:
    "Lead discovery, deduplication, live website and email verification, and prioritized outreach for SaaSquatch Leads.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#f7f8fa] text-slate-800 antialiased selection:bg-indigo-100 selection:text-indigo-900">
        {children}
      </body>
    </html>
  );
}
