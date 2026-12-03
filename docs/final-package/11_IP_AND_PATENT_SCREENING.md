# 11 — IP and patent screening (preliminary; not legal advice)

This is an engineering student's preliminary screening, not a legal opinion, freedom-to-operate analysis or patentability
search. **Before any filing, publication, public GitHub push, IPD exhibition or conference submission, consult a registered
Indian patent agent and your institution's IP policy office.** Patent filing is not a project objective.

## 1. What could be a technical distinction (candidates only)

| ID | Candidate element | Why it might be technical | Closest known art | Honest assessment |
|---|---|---|---|---|
| T1 | Share-aware concurrency compensation: a gateway estimates total outstanding requests at pod *b* as its own outstanding count divided by its estimated share of *b*'s admissions, where the share is computed from a cumulative admission counter carried in the pod's response metadata | changes how a network device estimates remote load without a coordinator; measured to reduce tail latency with unequal gateway shares (simulation) | C3 (NSDI'15) uses outstanding × number of clients | possibly new detail; not searched in patent databases; simple arithmetic may be judged obvious |
| T2 | Pooling per-request service-time receipts across gateway replicas into one per-(pod × class) estimator, with fall-back to local evidence when the exchange fails | removes the per-gateway evidence partition that caused missed and false exclusions | shared-state/gossip practice; Panorama-style observers | likely obvious to a skilled person |
| T3 | Receipt plausibility bound: backend-reported service + admission wait must explain the picker-observed latency; otherwise the picker-observed bound replaces the receipt | security/robustness effect on a network control loop | input validation; anomaly detection | likely obvious |
| T4 | The combination (class-scoped peer attribution + shared-failure guard + capacity-gated exclusion + fleet probe budget + staged recovery) | measurable system behaviour | A10 Networks US 9,609,052 family; Amazon US 8,949,658; Envoy outlier detection | combination of known elements; inventive step doubtful |

## 2. Closest patents found (claims summarised from the documents; status as listed by Google Patents, not verified)

| Patent | Owner | Gist of claim 1 | Difference from GrayBench |
|---|---|---|---|
| US 9,609,052 (priority 2 Dec 2010) and continuations US 9,961,136, US 10,178,165, US 10,516,730 — "Distributing application traffic to servers based on dynamic service response time" | A10 Networks | gateway times each request; compares with an expected processing time looked up by a *service attribute* (dependent claim: URL, protocol, domain, web folder, document type); marks the server **busy** when exceeded by a threshold and buffers new requests until not busy | absolute expected times per attribute vs peer-relative per-(pod × class) statistics; busy flag per server, not per class; buffering, not class-scoped exclusion with capacity guards. **This family is the closest art and must be read in full by the agent.** |
| US 8,949,658 — "Load balancer host selection and fault detection" | Amazon Technologies | sampled response times per host; a host whose response time deviates from the others by more than a threshold (claim 1: shorter, i.e. fast-failing) is removed from routing | host level, no request classes |
| US 10,320,680 — "Load balancer that avoids short circuits" | (Amazon per listing) | reduces load on hosts responding faster than expected | host level |
| US 6,351,775 — "Loading balancing across servers in a computer network" | (listed with class mapping) | maps request classes to servers | static class mapping, no health inference |

No Google patent for Prequal-style probing was found in a quick web search; patent databases were not searched.

## 3. Indian law points to raise with the agent

- **Section 3(k)** excludes "a mathematical or business method or a computer programme per se or algorithms". The
  CGPDTM published new *Guidelines for Examination of Computer Related Inventions (CRIs) 2025* (notified 29 July 2025),
  with a stepwise test for 3(k) informed by case law such as *Ferid Allani v. Union of India* (Delhi HC, 2019). A routing
  method is likely to be examined for a **technical effect/contribution** in a computer network rather than as an algorithm.
- **Grace period is narrow.** Section 31 covers only (a) display at a government-notified exhibition, (b) publication
  resulting from it, (c) unauthorised use during it, and (d) a paper read before a learned society or published with consent
  in its transactions — if the application is filed within 12 months; the 2024 Rules (Rule 29A, Form 31) formalise the claim.
  It is not a general grace period, and Europe has none. **A public GitHub repository, arXiv preprint or IPD poster is
  likely novelty-destroying elsewhere.** File a provisional application *before* disclosure if filing is wanted at all.
- **Ownership:** student/university IP policy may assign rights to the institution; check before any decision.
- **Open source:** a decision to keep the testbed open (recommended for the research contribution) and to patent T1–T3 must
  be taken together; publishing first forecloses patents in strict-novelty jurisdictions.

## 4. Questions for the patent professional

1. Does the A10 family (US 9,609,052 et seq.) anticipate per-class slowness detection with peer-relative thresholds?
2. Is T1 (share-aware compensation using backend admission counters) novel and non-obvious over C3 and the A10 family?
3. How would the CRI Guidelines 2025 treat claims framed as "a network gateway system that … reduces tail latency"?
4. Would an IPD demonstration at the institute count as disclosure, and does any Section 31 exception apply?
5. Cost/benefit of a provisional application versus defensive publication of the benchmark?

## 5. Recommendation

Do **not** pursue filing as a project goal. If the agent sees merit in T1 after a proper search, consider a provisional
application before the first public paper or repository (month 18–20 in `15_TWO_YEAR_IPD_ROADMAP.md`); otherwise publish
openly (defensive publication) — the research contribution is the benchmark and the measured results, not the patent.

Sources: CRI Guidelines 2025 listing https://www.ipindia.gov.in/Patents/guidelines_patents ·
Section 31 text https://ipindia.gov.in/writereaddata/Portal/ev/sections/ps31.html ·
grace-period analysis https://www.intepat.com/blog/grace-period-under-section-31-of-the-patents-act-in-india ·
Rule 29A/Form 31 https://asiaiplaw.com/index.php/article/when-does-public-display-become-prior-art-anticipation-under-the-patents-act-1970 ·
US 9,609,052 https://patents.google.com/patent/US9609052 · US 8,949,658 https://patentimages.storage.googleapis.com/48/38/d2/00735b2fce5125/US8949658.pdf ·
US 10,320,680 https://uspto.report/patent/grant/10320680 · US 6,351,775 https://patents.google.com/patent/US6351775.
