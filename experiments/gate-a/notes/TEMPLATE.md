# Gate A interview notes — P0n

<!--
Copy to notes/P01.md … P08.md (file name = id). Fill every table cell; tally.py parses the two tables below strictly
(field names exactly as written, one row each, no extra rows). Answers are anonymised before the file is committed:
replace names of people, companies, customers, products, internal systems, hostnames, URLs and locations with a
bracketed generic term, e.g. [company], [payments service], [search endpoints], [cloud provider]. Keep everything else
verbatim. Never write an answer that the interviewee did not give.
-->

## Metadata

| field | value |
|---|---|
| id | P0n |
| data | real |
| date | YYYY-MM-DD |
| interviewer | RL / EL / SV |
| role_category | platform / sre / devops / backend / other |
| company_size_band | 1-49 / 50-249 / 250-999 / 1000+ / unknown |
| consent_notes | yes |
| consent_recording | yes / no |
| screen_kubernetes | yes / no |
| screen_envoy_ingress | yes / no |
| screen_two_replicas | yes / no |

<!-- data: "real" for an interview held by the team; "SYNTHETIC" only in test fixtures (tally.py refuses those). -->

## Answers (verbatim, anonymised)

### Q1. Describe the last time one pod was slow but healthy.

> 

### Q2. Was it slow for all endpoints or some? Which?

> 

### Q3. How was it detected and how long did it take?

> 

### Q4. What did you do?

> 

### Q5. What load-balancing settings do you use per route?

> 

### Q6. Would you add a small response-header middleware to get faster mitigation?

> 

### Q7. What would make you trust an automatic steering component (shadow, canary, kill switch)?

> 

### Other remarks (optional)

> 

## Coding

<!--
coder_1 and coder_2 code independently (definitions: experiments/gate-a/README.md "Coding"). Values: class_specific,
subset_of_pods, last_12_months: yes / no / unclear; the other three: yes / no. Leave "agreed" as "-" while the two
coders agree; when they differ, tally.py lists the disagreement, and "agreed" is filled only after the discussion.
-->

| field | coder_1 | coder_2 | agreed |
|---|---|---|---|
| class_specific | | | - |
| subset_of_pods | | | - |
| last_12_months | | | - |
| manual_action | | | - |
| names_family | | | - |
| names_workaround | | | - |

## Coding evidence

<!-- Per code, the question number and the words in the answers above that support it. Quote only the answers above. -->

- class_specific: 
- subset_of_pods: 
- last_12_months: 
- manual_action: 
- names_family: 
- names_workaround: 
