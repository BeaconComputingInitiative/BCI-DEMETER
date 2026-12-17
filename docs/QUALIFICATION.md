# Qualification and release gates

**BEACON COMPUTING INITIATIVE**  
**Developer:** Chance Joaquin Boone  
**Developer Seal:** CJB-DEV-2026-12  
**Project:** P0018 — DEMETER  
**Campaign:** BCI-DEMETER-GITHUB-002  
**Documentation date:** 2026-12-17  
**Production:** HOLD

## Evidence classifications

- Published: source or documentation visible in GitHub.
- Reported: a milestone recorded in prior local development summaries; original artifacts have not been revalidated in this documentation campaign.
- Planned: architectural direction or a requirement, not an implementation claim.
- Qualified: an explicitly scoped acceptance test with retained evidence; not a blanket production endorsement.

## Current status

| Area | Status | Limitation |
| --- | --- | --- |
| Reviewed foundation and source subset | Published | Source manifest covers 11 files; not a complete distribution |
| Functional regression | Reported passing established suite | Does not establish paraphrase or contradiction generalization |
| Semantic paraphrases and contradiction | HOLD | Prior functional evaluation reported weaknesses |
| SC46 | HOLD | Historical and contradiction gates not met; composition test narrowly below threshold |
| SC47 | Diagnostic only / HOLD | Interventions explored; no promotion inferred |
| Persistent memory | Reported storage and recovery evidence | Neural retention and consolidation require qualification |
| Runtime 01.5.1 | Reported candidate | Local source and manifest not reconciled here |
| DEMETER-IRIS integration | Candidate / HOLD | Simulated adapter evidence is not live engine or UI qualification |
| CITADEL / TITAN deployment | Direction / HOLD | No end-to-end production deployment established |

## Promotion conditions

Promote a candidate if and only if all applicable authorized acceptance gates are satisfied: source and checkpoint integrity, independently held-out reasoning and uncertainty tests, contradiction handling, retention and rollback, reproducibility, integration compatibility, and explicit release approval. Keep failures and negative results in the record. No new model evaluation, training, release or approval was performed by this documentation campaign.

## Reproducibility and disclosure

Record dates, candidate identity, input provenance, configuration, evaluation denominators, thresholds, results and limitations with exact artifact hashes in the controlled engineering record. Publish only reviewed, non-sensitive summaries. The public repository must not be treated as the authoritative store for private checkpoints, datasets, memory records, credentials or internal governance materials.

Verify published source and documentation separately from a checkout:

```sh
sha256sum -c SHA256SUMS
sha256sum -c docs/SHA256SUMS
```

Checksums establish byte integrity against a trusted manifest, not authorship or production qualification.
