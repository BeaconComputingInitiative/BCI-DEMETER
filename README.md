# BCI DEMETER — Native Intelligence Engine

**BEACON COMPUTING INITIATIVE**  
**Developer:** Chance Joaquin Boone  
**Developer Seal:** CJB-DEV-2026-12  
**Project:** P0018 — DEMETER  
**Campaign:** BCI-DEMETER-GITHUB-002  
**Documentation date:** 2026-12-17

**Release status:** Research / production qualification not established.

**Official website:** [Explore DEMETER & IRIS](https://beaconcomputinginitiative.com/demeter/) · [Beacon Computing Initiative](https://beaconcomputinginitiative.com/) · [Research collaboration](https://beaconcomputinginitiative.com/#connect)

**Related workspace:** [CITADEL](https://beaconcomputinginitiative.com/citadel.html). The presentation is a research overview, not a claim of production readiness.

## Overview
DEMETER is BCI's native neural intelligence research engine, developed to investigate evidence-conditioned reasoning, explicit uncertainty, semantic relationships, persistent knowledge and controlled learning. It is the intended intelligence layer behind IRIS (the successor presentation identity to CHRONOS), the human-facing interaction interface, both on Ubuntu and within CITADEL, BCI's enterprise platform. These integration targets are architectural direction, not a claim of completed deployment.

## Origin: from ORBIT11 to DEMETER
ORBIT11 is the foundational research program through which BCI investigated model construction, computational intelligence, modular reasoning, learning and qualification. Its earlier Septaneural Agentic Architecture was subsequently superseded by Unified Modular Intelligence. DEMETER represents a distinct native model development effort informed by that research, not a rename of ORBIT11. The published F01 foundation explicitly identifies itself as independently initialized, with no inherited weights. No direct transfer of ORBIT11 source or checkpoints is asserted. See [Research transition](docs/ORBIT11-TO-DEMETER.md) for dated provenance.

## What we retained from ORBIT11

ORBIT11 established valuable engineering principles: native model construction, modular cognitive responsibilities, explicit uncertainty, evidence-conditioned inference, separation of reasoning from expression, persistent knowledge and feedback, and independent qualification. DEMETER implements selected principles through its independently initialized F01 foundation, learned clause-level Repair/R04/R08 models and Memory R01 subsystem. The [research achievement and implementation matrix](docs/ORBIT11-TO-DEMETER.md#what-orbit11-got-right-and-how-demeter-applies-it) explains each correspondence, its evidence and its remaining limits. Research inheritance is not the same as weight or source-code inheritance.

## Published architecture
| Component | Observed implementation |
| --- | --- |
| F01 foundation | PyTorch transformer encoder, relational encoder, classification heads and restricted expression decoder |
| Representation | UTF-8 byte encoding; vocabulary 303; width 128; four attention heads; context 1024 |
| Reasoning | Three-state conclusion (False, True, Unknown); six typed operators (AND, OR, NOT, IMPLIES, IFF, XOR) |
| F01 layers | Four encoder layers, one relation layer, two decoder layers; feed-forward width 256 |
| Clause-level Repair | Byte embedding, character convolution, bidirectional GRU, learned role and match heads |
| R04 | Role-restricted token equality, learned alignment and aggregation |
| R08 | Learned clause sufficiency and cross-clause aggregation |
| Memory R01 | Local SQLite record storage, full-text indexing, aliases, feedback, SHA-256 record integrity and private filesystem checks |

### Reasoning pipeline
```text
Evidence + question -> encoding -> learned role/relationship representations
                   -> clause relevance and sufficiency -> conclusion logits
                   -> restricted expression pathway (F01)
```
F01 uses typed structured fixtures, not unrestricted natural language. The clause-level pilot supports bounded evidence and question inputs; its published encoder limits evidence to five clauses, each to 32 tokens and each token to 32 UTF-8 bytes. Training supervision and inference features must be distinguished. Exact token equality is an explicit feature, not proof of general semantic understanding. Scores are not calibrated probabilities without separate validation.

## Memory and learning
Memory R01 implements persistent records and retrieval with integrity checks, duplicate handling, correction history and conflict reporting. This storage mechanism is distinct from learned neural recall. Writing a record is not equivalent to updating model weights; retention and consolidation require separate evaluation. Integrity hashes detect changes but are not digital signatures or encryption.

## Product boundaries
- ORBIT11: foundational research and historical experimental architecture.
- DEMETER: native intelligence engine.
- IRIS: visual and interaction layer; historical CHRONOS presentation work is preserved.
- CITADEL: enterprise platform and deployment environment.
- TITAN: proposed distributed computing infrastructure; integration direction, not a qualified dependency.

## Current development direction
The local development record describes a ten-module Unified Cognition Module, runtime candidate 01.5.1, self-filesystem development and integrity-gated IRIS synchronization on startup and after training. These are reported development milestones or requirements, not verified contents of this public repository. See [architecture](docs/ARCHITECTURE.md), [qualification](docs/QUALIFICATION.md), [development log](docs/devlogs/DEMETER-DevLog-2026-12-17.md) and [changelog](CHANGELOG.md).

## Qualification and reproducibility
The public repository contains a reviewed source subset, not an assertion that a complete runnable distribution, trained checkpoint, corpus, or installation package is available. Production promotion occurs if and only if the applicable documented acceptance gates pass, including held-out semantic evaluation, uncertainty and contradiction handling, retention, reproducibility, integrity, and authorized integration. No new test execution or production approval is claimed by this documentation update.

## Source provenance
- [Reviewed DEMETER source publication](https://github.com/BeaconComputingInitiative/BCI-DEMETER/commit/bb1f446832b81ec8cd6926345d8245bceb7ca345)
- [Source integrity manifest commit](https://github.com/BeaconComputingInitiative/BCI-DEMETER/commit/f7f06840273f577fc5239df3e8dfb72d5c30a62f)
- [ORBIT11 research repository](https://github.com/BeaconComputingInitiative/BCI-Orbit11)
- [Development history](docs/ORBIT11-TO-DEMETER.md)
- Documentation integrity: [separate SHA-256 manifest](docs/SHA256SUMS); verify exact checked-out bytes with `sha256sum -c docs/SHA256SUMS` from the repository root. The original source manifest is preserved.

## Attribution
Beacon Computing Initiative — developer attribution: Chance Joaquin Boone. Source availability does not by itself grant a license; refer to applicable repository licensing terms.
