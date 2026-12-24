# A²PEC Assurance Studio

A standalone Streamlit application for authoring and presenting temporal,
argumentation-based cybersecurity assurance cases.

The app implements the compact A²PEC kernel described in *Temporal
Argumentation for Continuous Cyber-Safety Assurance of AI-Enabled Aerospace
Systems*. It is deliberately separate from the APEC-PS post-quantum
cryptography scanner.

## What it does

- accepts a top assurance claim and hierarchical Claims, Strategies, Contexts,
  Assumptions, Justifications, Hazards, and Controls;
- supports primary and additional parents for shared dependencies;
- associates each subclaim with a continuous assurance fluent;
- records proof-events in the form `e = <<Phi, c>, w>`;
- distinguishes support, rebuttal, undercut, undermine, mitigation, and
  validation;
- resolves attacks against either claims or earlier proof-events;
- evaluates each branch over time as **Active**, **Clipped**, or
  **Undecided**;
- retains the temporal predicates `Initiates`, `ActiveAt`, `Clipped`,
  `Terminates`, and `ReValidated`;
- provides a guided New Case Wizard for complete examples, starter templates,
  or blank assurance cases;
- uses the same domain library for starter templates and complete examples;
- includes importable examples for UAV detect-and-avoid, cloud platform
  security, IoT medical device security, satellite communications, and AI
  model monitoring/drift;
- renders an animated presentation-oriented assurance timeline;
- explains why a selected claim is Active, Clipped, or Undecided at a selected
  temporal stage;
- maintains an evidence registry with hashes, owners, lifecycle dates, and claim links;
- keeps defeaters open until mitigation explicitly resolves them;
- stores immutable case versions in SQLite;
- compares baselines and identifies affected paths to the top claim;
- records ownership, review status, due dates, comments, and independent sign-off;
- provides Undo/Redo for case mutations;
- checks cases for unsupported claims, stale evidence, missing warrants, and unresolved attacks;
- renders a searchable and filterable argument/evidence graph;
- imports and exports OSCAL Assessment Results;
- ingests GitHub, GitLab, SIEM, MLflow, and generic webhook signals; and
- exports JSON, SACM-profile XML, OSCAL JSON, CSV, SVG, standalone HTML, and
  polished configurable PDF reports.

The bundled example library demonstrates several assurance situations:
UAV detect-and-avoid, cloud platform security, IoT medical device security,
satellite communications, and AI model monitoring/drift. The UAV example
reproduces the five-stage storyline from the paper: initial validation, a
cyber-AI anomaly, assurance review, mitigation and revalidation, and continuous
monitoring.

## Project structure

```text
a2pec-assurance-studio/
|-- a2pec/
|   |-- diffing.py      baseline comparison and change impact
|   |-- engine.py       localized temporal evaluation
|   |-- graph.py        argument and evidence graph
|   |-- health.py       assurance-case quality diagnostics
|   |-- integrations.py webhook normalization
|   |-- notifications.py actionable assurance alerts
|   |-- oscal.py        OSCAL Assessment Results exchange
|   |-- repository.py   SQLite versions and audit snapshots
|   |-- reports.py      interoperability and reports
|   |-- sample_case.py  UAV case from the paper
|   |-- schema.py       claims, proof-events, and case model
|   `-- timeline.py     temporal-board renderer
|-- tests/
|   |-- test_api.py
|   `-- test_engine.py
|-- api.py              optional REST/webhook service
|-- app.py
|-- requirements.txt
`-- .streamlit/config.toml
```

## Evaluation rules

| Proof-event | Argument target | Fluent effect | Visible state |
|---|---|---|---|
| Support | claim | `Initiates` / `ActiveAt` | Active |
| Undercut | warrant | `Clipped` | Clipped |
| Undermine | premise/evidence | `Clipped` | Clipped |
| Rebut | claim | `Terminates` | Undecided |
| Mitigation | affected branch | `ReValidated` | Active |
| Validation | affected branch/top claim | `ReValidated` | Active |

The top claim is Active only while all critical fluents are Active. If any
critical fluent is Clipped, the top claim is Clipped. Otherwise it is
Undecided. Supporting evidence never erases an unresolved attack; a mitigation
or validation event must explicitly identify the defeater it resolves.

## Interoperability profile

The SACM XML export maps claims, decomposition, inference and counter-evidence
relations, proof-event metadata, and artifact assets into the SACM 2.3
namespace. It is an exchange profile for the prototype, not a claim of complete
OMG conformance or tool qualification.

The OSCAL export maps proof-events to observations, defeaters to risks,
evidence artifacts to back-matter resources, and resolution state to open or
closed risk status. The importer reconstructs a new A²PEC case from OSCAL
Assessment Results JSON.

## Scope

This is a research prototype. It makes assurance changes explicit and
traceable, but it does not define regulatory acceptance thresholds or replace
independent assurance review.
