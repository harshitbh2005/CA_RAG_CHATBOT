import type { Metadata } from "next";
import "./globals.css";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "ArthaCA — AI Chartered Accountant & Indian Tax RAG",
  description:
    "Hybrid RAG Indian Chartered Accountant assistant with Qdrant BM25+Vector search, Cross-Encoder reranking, deterministic tax calculators, PDF citations, and RAGAS evaluation.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
        <Navbar />
        <main className="flex-1 flex flex-col">{children}</main>
      </body>
    </html>
  );
}
