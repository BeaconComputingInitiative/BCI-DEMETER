# DEMETER architecture and integration boundaries

**BEACON COMPUTING INITIATIVE**  
**Developer:** Chance Joaquin Boone  
**Developer Seal:** CJB-DEV-2026-12  
**Project:** P0018 — DEMETER  
**Campaign:** BCI-DEMETER-GITHUB-002  
**Documentation date:** 2026-12-17  
**Production:** HOLD

## System identity

| Component | Responsibility | Status |
| --- | --- | --- |
| DEMETER | Native neural intelligence engine, evidence-grounded reasoning, memory and controlled learning | Research and development |
| IRIS | Visual and voice presentation; successor identity to the CHRONOS presentation work | Integration direction; live interface unqualified |
| CITADEL | Enterprise workspace and deployment environment | Integration target |
| TITAN | Distributed resource and computing fabric | Proposed infrastructure direction |
| ORBIT11 | Foundational research and historical engineering record | Archived |

IRIS is not the intelligence engine. DEMETER is not a renaming of ORBIT11. Historical CHRONOS material remains attributable to its original identity. No independent model or checkpoint inheritance is inferred.

## Runtime and cognition

The local development record describes runtime candidate 01.5.1 and a ten-module Unified Cognition Module. The public repository contains an earlier, reviewed source subset; it does not contain a verified full runtime distribution. The following responsibilities describe the current architectural direction, not a verified module-by-module inventory.

| Responsibility | Evidence boundary |
| --- | --- |
| Representation and semantic interpretation | Published F01 and clause-level source |
| Evidence, relation and conclusion evaluation | Published foundation, relational and contextual source |
| Numeric and computational reasoning | Runtime development direction |
| Context, intent and expression | Restricted published decoder; broader runtime development |
| Adaptive processing and scheduling | Published scheduler; runtime integration not qualified |
| Memory, recovery and presentation adapters | Published memory subset; local runtime and integration candidates reported |

The ten-module count is a project decision. Exact module names, entrypoints, interfaces and hashes must be reconciled against the local runtime manifest before being described as a verified inventory.

## Persistent memory and learning

Memory R01 provides SQLite storage, retrieval, correction history and integrity checks. Neural recall and consolidation are separate from database persistence. The self-filesystem candidate is intended to expose controlled identity and state artifacts. A successful write does not establish learned recall, durable retention or safe promotion.

## IRIS synchronization design

IRIS should consume an integrity-checked, versioned DEMETER state snapshot on startup and after successful training or runtime updates. A candidate update becomes visible if and only if its applicable integrity and compatibility gates pass. Preserve the last accepted snapshot on failure; distinguish candidate state from the active baseline. Do not expose credentials, personal memory or raw training records to presentation clients. This is a design requirement, not a claim that automatic synchronization has been demonstrated.

## Deployment boundaries

The standalone Ubuntu application and the CITADEL workspace are intended presentation environments. TITAN is a proposed infrastructure relationship, not a runtime dependency established by this repository. The local integration candidate used simulated intelligence and inert adapters; native rendering, live voice and end-to-end engine connectivity require separate testing.

See [qualification](QUALIFICATION.md), [development log](devlogs/DEMETER-DevLog-2026-12-17.md) and [research transition](ORBIT11-TO-DEMETER.md).
