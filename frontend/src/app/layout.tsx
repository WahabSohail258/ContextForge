import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { QueryProvider } from "@/components/providers/QueryProvider";
import { Toaster } from "sonner";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "RAG Research Assistant — Agentic Multimodal AI",
  description:
    "Production-ready RAG system with multi-agent AI, multimodal document understanding, and streaming responses.",
  keywords: ["RAG", "AI", "research assistant", "document analysis", "LangGraph"],
  openGraph: {
    title: "RAG Research Assistant",
    description: "Agentic Multimodal RAG Research Assistant",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className={`${inter.variable} font-sans antialiased`}>
        <QueryProvider>
          {children}
          <Toaster
            theme="dark"
            position="bottom-right"
            toastOptions={{
              style: {
                background: "hsl(222 25% 12%)",
                border: "1px solid hsl(217 32% 20%)",
                color: "hsl(210 40% 96%)",
              },
            }}
          />
        </QueryProvider>
      </body>
    </html>
  );
}
