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
  title: "ContextForge — Agent Skill Studio",
  description:
    "Turn team knowledge into grounded agent skills. Build, test, review source changes, and export portable skill packages.",
  keywords: ["agent skills", "AI", "knowledge", "skill studio", "ContextForge"],
  openGraph: {
    title: "ContextForge",
    description: "Teach your agents how your team works.",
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
