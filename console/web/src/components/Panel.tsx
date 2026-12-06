// A raised panel: title, evidence pill, provenance chip, then body.
import type { ReactNode } from "react";

export function Panel({
  title,
  id,
  pill,
  provenance,
  tools,
  children,
  flush = false,
}: {
  title: string;
  id?: string;
  pill?: ReactNode;
  provenance?: ReactNode;
  tools?: ReactNode;
  children: ReactNode;
  flush?: boolean;
}) {
  const headingId = id ? `${id}-title` : undefined;
  return (
    <section className="panel" aria-labelledby={headingId} id={id}>
      <div className="panel-head">
        <h2 id={headingId}>{title}</h2>
        {tools}
        {pill}
        {provenance}
      </div>
      <div className={flush ? "panel-body flush" : "panel-body"}>{children}</div>
    </section>
  );
}
