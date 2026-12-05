# Gate A — recruiting

Sources: `progress-tracker.md` §6, `project-overview.md` §3, product strategy §1, final package 13 §1. Contact details
and names never enter git: they live only in `experiments/gate-a/private/` (git-ignored).

## Who qualifies (persona)

Recruit 8 engineers who work on the platform, SRE or infrastructure side and whose company runs an HTTP API on Kubernetes
behind Envoy-based ingress with ≥ 2 replicas (tracker §6). Preferred, matching the persona of project-overview §3:

| Screen (record in the notes as `screen_*`) | Required |
|---|---|
| `screen_kubernetes`: their service runs on Kubernetes | yes |
| `screen_envoy_ingress`: traffic enters through Envoy-based ingress (Envoy Gateway, another Envoy-based gateway or controller, or Envoy itself) | yes |
| `screen_two_replicas`: ≥ 2 ingress/gateway replicas | yes |
| hands-on operational role (on call, incident response or load-balancing configuration) | yes (role category) |
| multi-tenant B2B SaaS with ≥ 3 endpoint families on different resources | preferred, not required |

Kit recommendation (not from tracker §6): do not recruit people who have worked with the team on GrayBench, nor more
than two people from the same company (so that one organisation does not dominate 8 interviews). Ask the screening questions before booking a call; record only the answers.

## Channels (in order of expected quality)

1. Personal and university network: supervisor contacts, alumni working in platform/SRE roles, industry partners of the
   department.
2. Professional networking (LinkedIn): engineers whose public profile lists platform/SRE work with Kubernetes and Envoy.
   One message per person, no follow-up beyond one reminder.
3. Community spaces for Kubernetes, Envoy and SRE practitioners (community chat workspaces, local meetups, university
   or industry talks). **Read each community's rules first**; post only where research requests are allowed, and
   preferably ask the moderators.
4. Referrals: at the end of each call, ask whether they know one more person who fits (no pressure; they pass on our
   message, we do not ask for contact details of third parties).

Log every contact in the filled copy of `recruiting_tracker_TEMPLATE.md` in `private/` (IDs, channel, dates, status).

## Outreach rules

- Plain and honest: it is student research, unpaid, 30 minutes, notes only.
- No product promises, no sales, no "early access", no claim that anything works. GrayBench is not offered to anyone.
- Do not describe the hypothesis (class-specific slowdowns on some pods); describe the topic broadly so that answers are
  not primed (see `guide.md` "What not to ask").
- One reminder at most; a "no" or no answer is final.

## Template — e-mail

> Subject: 30-minute research interview: how platform teams handle latency problems behind Envoy on Kubernetes
>
> Hello [first name],
>
> I am [your name], a student at [university] working on a two-year research project with [supervisor name] on load
> balancing and latency problems in services that run on Kubernetes behind Envoy-based gateways.
>
> We are interviewing eight platform/SRE engineers about how their teams notice and deal with latency problems in
> practice. It would be a 30-minute video call at a time that suits you. This is research only: we are not selling
> anything and there is no product to offer.
>
> We take notes only (no recording unless you explicitly agree), remove names of people, companies and systems, and
> refer to you only by a code such as "P03". You can stop at any time, skip any question, or withdraw your notes later.
>
> Would you be open to a call in the next few weeks? If it is not a fit, a short "no" is perfectly fine.
>
> Thank you,
> [your name], [university], [contact e-mail]

## Template — LinkedIn (connection note or message, ≤ 300 characters for a note)

> Hi [first name], I'm a student at [university] researching how platform/SRE teams handle latency problems on
> Kubernetes behind Envoy. Would you do a 30-min interview? Research only, nothing to sell, notes anonymised. A "no" is
> fine. Thanks, [your name]

Follow-up message after a connection is accepted: use the e-mail body above without the subject line.

## Screening reply (after a "yes")

> Thank you! Three quick questions so we know the interview fits: (1) Does your service run on Kubernetes? (2) Does
> traffic enter through an Envoy-based gateway or ingress? (3) Does that gateway run with two or more replicas? Then
> I will send a few time slots and the consent text.

Send `consent.md` with the booking so the interviewee can read it before the call.
