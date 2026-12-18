import type { ReactNode } from "react";

export default function AuthorityLayout({ children }: { children: ReactNode }) {
  return <div className="mx-auto w-full max-w-7xl p-4 md:p-6">{children}</div>;
}
