import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GroupLessonCoach",
  description: "AI feedback for group lesson recordings",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased min-h-screen font-sans">
        {children}
      </body>
    </html>
  );
}
