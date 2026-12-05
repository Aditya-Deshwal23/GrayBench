# Gate A — consent text

Send with the booking; read the short version aloud at the start of the call and record the answers in the notes
(`consent_notes`, `consent_recording`). Before the first interview the supervisor (SV) confirms whether the university's
research-ethics process applies and, if it does, its approval or its own consent form replaces this text where they
differ.

## Full text (sent in advance)

**Project.** [Project title], a two-year student research project at [university], supervised by [supervisor name]. We
study how load balancing and latency problems are handled in services on Kubernetes behind Envoy-based gateways.

**What we ask.** A 30-minute conversation about your experience. There are no right answers. You can skip any question
and stop at any time without giving a reason.

**What we record.** Written notes only. We record audio or video **only if you explicitly agree** at the start of the
call; you can say no and still take part. A recording is kept on the interviewer's computer only, used to check the
notes, and deleted once the notes are checked.

**How we anonymise.** You are referred to by a code (P01 … P08). The notes keep only the interview date, a role category
(e.g. "SRE") and a company-size band (e.g. "250–999 employees"). We remove names of people, companies, customers,
products, systems, hostnames and locations before the notes are stored with the project. Your contact details stay in a
private file that is never published.

**How we use it.** Anonymised notes may be quoted in project reports and publications, and the project repository may be
public. We count how many interviewees describe certain kinds of incidents. We do not sell, share or publish contact
details.

**Your right to withdraw.** You can withdraw at any time, also after the call, by writing to [contact e-mail] and
mentioning the date of the call. We then delete your notes and any recording, and do not use them in anything not yet
published.

**Nothing in return.** This is research, not a sales conversation. Nothing is offered or promised.

## Short version (read aloud; tick in the notes)

1. "We take written notes. Is that OK?" → `consent_notes: yes` (if no, end the call politely; nothing is stored).
2. "May we also record, only to check our notes, deleted afterwards? It is fine to say no." → `consent_recording: yes/no`.
3. "You will appear only as a code; we remove names of people, companies and systems. You can skip questions, stop, or
   withdraw later by e-mail."
