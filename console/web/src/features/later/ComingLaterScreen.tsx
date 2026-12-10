// A "Coming later" area (ui-context Amendment UI-A2): its title and, in plain words, what it will
// show and what has to exist first. No numbers, no controls, no sample rows (tested).
import { SECTIONS } from "../../app/sections";
import { Tag } from "../../components/Tag";

export function ComingLaterScreen({ id }: { id: string }) {
  const section = SECTIONS.find((s) => s.id === id);
  const later = section?.later;
  if (!section || !later) return null;
  return (
    <div className="page">
      <div className="page-head">
        <h1>{section.label}</h1>
        <Tag kind="later" />
        <p className="lead">{later.summary}</p>
      </div>
      <section className="panel" aria-labelledby="later-title">
        <div className="later">
          <h2 id="later-title">What it will show</h2>
          <ul>
            {later.willShow.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <h2>What has to exist first</h2>
          <ul>
            {later.needsFirst.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          {later.never ? (
            <>
              <h2>What it will never do</h2>
              <ul>
                {later.never.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </>
          ) : null}
        </div>
        <div className="later-track" aria-hidden="true" />
      </section>
    </div>
  );
}
