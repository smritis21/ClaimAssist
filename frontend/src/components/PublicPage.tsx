import type { ReactNode } from "react";
import { PublicNav } from "./PublicNav";

export const REPO = "https://github.com/smritis21/ClaimAssist";
export const blob = (path: string) => `${REPO}/blob/main/${path}`;
export const raw = (path: string) => `${REPO}/raw/main/${path}`;

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <span>ClaimAssist, a portfolio project by Smriti Sridhar. Synthetic data only, not a real insurer.</span>
      <a href={REPO}>Source code on GitHub</a>
    </footer>
  );
}

/** Shell for the public pages: dark header band with the title, content, footer. */
export function PublicPage({ title, lede, children }: { title: string; lede: ReactNode; children: ReactNode }) {
  return (
    <div className="public-page">
      <div className="page-band">
        <PublicNav tone="dark" />
        <div className="page-band-inner">
          <h1>{title}</h1>
          <p>{lede}</p>
        </div>
      </div>
      <main>{children}</main>
      <SiteFooter />
    </div>
  );
}
