// The rail: pages available now, then the Coming-later areas. Plain links (Tab order follows the
// layout); the current page carries aria-current="page".
import { Link, useRouterState } from "@tanstack/react-router";
import { SECTIONS, sectionForPath, type Section } from "../app/sections";

function Item({ section, active }: { section: Section; active: boolean }) {
  return (
    <li>
      <Link to={section.path} aria-current={active ? "page" : undefined}>
        <span>{section.label}</span>
        <small aria-hidden="true">{section.hint}</small>
      </Link>
    </li>
  );
}

export function LeftRail() {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const active = sectionForPath(pathname)?.id;
  const now = SECTIONS.filter((s) => s.group === "now");
  const later = SECTIONS.filter((s) => s.group === "later");
  return (
    <nav className="rail" aria-label="Pages">
      <h2 className="rail-h" id="rail-now">
        Available now
      </h2>
      <ul aria-labelledby="rail-now">
        {now.map((s) => (
          <Item key={s.id} section={s} active={active === s.id} />
        ))}
      </ul>
      <h2 className="rail-h" id="rail-later">
        Coming later
      </h2>
      <ul aria-labelledby="rail-later" className="rail-later">
        {later.map((s) => (
          <Item key={s.id} section={s} active={active === s.id} />
        ))}
      </ul>
      <p className="rail-foot">
        Press <kbd>?</kbd> for keys, <kbd>⌘K</kbd> to find a page.
      </p>
    </nav>
  );
}
