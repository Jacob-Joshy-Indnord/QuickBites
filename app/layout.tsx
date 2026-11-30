/**
 * This root layout defines the document shared by the QuickBite preview route.
 * It provides the HTML language, a descriptive browser title, and the global
 * stylesheet used for browser defaults and Tailwind utilities. RootLayout
 * renders its children inside the document body and leaves all preview-specific
 * landmarks to the route itself. The layout does not install providers, check
 * authentication, read cookies, fetch data, or load remote fonts and scripts.
 * These constraints allow Next.js to pre-render the preview and let a signed-out
 * reviewer read its content directly. The document stays small and uses system
 * fonts so the preview remains independent of external services.
 */
import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import './globals.css';

export const metadata: Metadata = {
  title: 'QuickBite | Frontend preview',
  description: 'A standalone preview of the QuickBite interface.',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-[#f8f5ee] text-[#22291f] antialiased">{children}</body>
    </html>
  );
}
