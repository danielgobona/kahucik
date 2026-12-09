import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

const geistSans = localFont({
  src: "../fonts/Geist-Variable.ttf",
  variable: "--font-geist-sans",
  weight: "100 900",
  display: "swap",
});

const geistMono = localFont({
  src: "../fonts/GeistMono-Variable.ttf",
  variable: "--font-geist-mono",
  weight: "100 900",
  display: "swap",
});

const fredoka = localFont({
  src: "../fonts/Fredoka-Variable.ttf",
  variable: "--font-fredoka",
  weight: "300 700",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Kahúcik",
  description: "Playful live quiz games for friends and classrooms",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      className={`${geistSans.variable} ${geistMono.variable} ${fredoka.variable} min-h-full`}
    >
      <body className="min-h-full antialiased">{children}</body>
    </html>
  );
}
