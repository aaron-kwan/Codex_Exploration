import type { Metadata } from "next";
import { headers } from "next/headers";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  const requestHeaders = await headers();
  const host = requestHeaders.get("x-forwarded-host") ?? requestHeaders.get("host") ?? "localhost:3000";
  const protocol = requestHeaders.get("x-forwarded-proto") ?? (host.includes("localhost") ? "http" : "https");

  return {
    metadataBase: new URL(`${protocol}://${host}`),
    title: "Clarity — private statement budgeting",
    description: "A local-first workspace for parsing statement PDFs, reviewing spending, and learning your budget categories.",
    openGraph: {
      title: "Clarity — private statement budgeting",
      description: "Your statement data. Your device. Your budget rules.",
      images: [{ url: "/og-local.png", width: 1536, height: 1024, alt: "Clarity — Your statement. Your device." }],
    },
    twitter: { card: "summary_large_image", title: "Clarity", description: "Your statement data. Your device. Your budget rules.", images: ["/og-local.png"] },
    icons: { icon: "/favicon.svg", shortcut: "/favicon.svg" },
  };
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
