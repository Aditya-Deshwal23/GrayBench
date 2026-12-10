// A panel: title, the kind-of-data tag, tools (freshness, source), then the body.
import type { ReactNode } from "react";

export function Panel({
  title,
  id,
  tag,
  tools,
  children,
  flush = false,
}: {
  title: string;
  id: string;
  tag?: ReactNode;
  tools?: ReactNode;
  children: ReactNode;
  flush?: boolean;
}) {
  const headingId = `${id}-title`;
  return (
    <section className="panel" aria-labelledby={headingId} id={id}>
      <div className="panel-head">
        <h2 id={headingId}>{title}</h2>
        {tag}
        {tools ? <div className="panel-tools">{tools}</div> : null}
      </div>
      <div className={flush ? "panel-body flush" : "panel-body"}>{children}</div>
    </section>
  );
}
