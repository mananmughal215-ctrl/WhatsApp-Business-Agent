import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "WhatsApp Business AI Agent",
  description: "AI agent for your WhatsApp Business",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ur">
      <body>{children}</body>
    </html>
  );
}
