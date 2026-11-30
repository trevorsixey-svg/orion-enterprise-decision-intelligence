import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "ORION AI | Enterprise Decision Intelligence",
  description: "An enterprise workspace for predictive modelling, causal inference, forecasting and scenario optimisation.",
  applicationName: "ORION AI"
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
