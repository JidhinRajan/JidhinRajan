# Order-to-workshop reconciliation

**AI-assisted portfolio prototype · Python 3.10+ · Synthetic data · Read-only**

This educational proof of concept was prepared with ChatGPT/Codex as a starting point for hands-on learning and review. It is not built for, deployed at, or validated by any real jewellery business. All records are fictional. No real customer, financial or operational data is included.

## Problem and proposed workflow

In a hypothetical made-to-order manufacturing or retail business, sales and workshop teams use separate systems. Manually comparing spreadsheets to workshop status records takes time and creates a risk of missed handoffs, duplicate entries, incorrect quantities and late work.

The demo automates a daily comparison while keeping humans responsible for correcting records.

```mermaid
flowchart LR
  A[Sales CSV] --> C[Validate and normalise]
  B[Workshop JSON or local HTTP API] --> C
  C --> D[Match by order ID]
  D --> E[Identify exceptions]
  E --> F[JSON report and issue counts]
  F --> G[Operations team reviews and resolves]
```

## Run locally

No third-party dependencies or API credentials. From this folder:

```bash
python reconcile.py --sales sales.csv --workshop workshop.json --as-of 2026-12-18
python -m unittest -v
```

The file-based command prints a structured JSON report to stdout. Save it to a new file if desired by appending `> report.json`.

### Simulated systems integration

In one terminal from this folder, start a local static mock API:

```bash
python -m http.server 8000 --bind 127.0.0.1
```

In another terminal from this folder:

```bash
python reconcile.py --sales sales.csv --workshop-url http://127.0.0.1:8000/workshop.json --as-of 2026-12-18
```

Stop the mock server with Ctrl+C after the demonstration. The HTTP source is intentionally limited to localhost/127.0.0.1; this is not a live third-party API integration.

## Example outcome

The supplied synthetic records were processed as of 18 December 2026. The generated [example report](example-report.json) contains:

| Metric | Result |
| --- | ---: |
| Sales rows processed | 8 |
| Workshop records processed | 7 |
| Sales rows passing this review | 2 |
| Sales rows flagged for review | 6 |
| Total exception records (sales and workshop) | 7 |

The two duplicate sales rows are both flagged instead of automatically choosing a winner. The output also detects a missing workshop order, overdue open order, quantity mismatch, invalid date and orphan workshop record. These are intentionally seeded examples, **not measured business outcomes**.

## Design choices and testing

- **Deterministic rules first:** record matching and quantities should not depend on a probabilistic language model.
- **Safety:** the tool reads only bounded local inputs or a local mock HTTP response; validates values; rejects redirects and non-local URLs; uses a request timeout; reports invalid input; makes no writes to source systems.
- **Human review:** ambiguous and invalid records are reported rather than silently overwritten or corrected.
- **Maintainability:** standard-library Python, separate parsing and reconciliation functions, synthetic fixtures and an executable test suite.
- **Tests:** eight unit tests cover the sample report, duplicate workshop records, invalid input format, invalid quantities, disallowed non-local URLs, completed and invalid statuses. Local HTTP mode was separately exercised and produced the same report as file mode.
- **Limitations:** no authentication, live systems, persistence, scheduling, dashboard, production deployment, retry policy, audit retention or automatic emails. The demo is not a mature reconciliation or security product.

## Proposed real-business implementation plan

Before implementing, interview sales, design, manufacturing and operations staff to map the actual process, confirm authoritative systems and identify costly exceptions. Validate the assumptions rather than assuming the hypothetical workflow matches reality.

| Priority | Proposal | Why |
| --- | --- | --- |
| 1 | Baseline manual effort; define matching rules; test on representative, sanitised data | High learning value, low implementation risk |
| 2 | Pilot read-only integration with authorised credentials and operational exception report | Quickly validate usefulness without changing data |
| 3 | Schedule runs, add monitoring, ownership, a retry policy and audit logging | Make the process reliable and supportable |
| 4 | Explore optional AI-generated exception summaries from approved, non-sensitive fields | Useful only after deterministic matching is trusted; require human verification |

### Acceptance criteria and impact measurement

- Every input row is either successfully checked or clearly flagged; no silent record loss.
- Duplicates and mismatches are never corrected automatically during the pilot.
- Operations staff can identify which records need attention and why.
- Compare **average reconciliation minutes per run**, **manual records checked**, **exception resolution time**, **false-positive rate**, and **missed exceptions** before and after the pilot.
- Real-world savings and adoption are unknown until measured with representative data and users.

### Deployment and handover

A production version would need an agreed hosting environment, least-privilege service accounts, secure secret storage, approved data retention, logging without exposing sensitive fields, monitoring, a rollback procedure, a named owner, user documentation and UAT. Start in a test environment with a read-only integration and obtain business sign-off before production use.

AI-assisted development can accelerate prototypes and tests. Any AI-generated code must still be reviewed, understood and validated by the person maintaining it. This demo does not use a language model at runtime.
