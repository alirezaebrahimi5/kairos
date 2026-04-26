import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/Providers";

export const metadata: Metadata = {
  title: "Kairos — Your workspace",
  description:
    "Kairos: an all-in-one productivity suite with Docs, Sheets, Slides, Mail, Drive, Calendar and Notes — organized across switchable spaces.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" data-theme="light">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
