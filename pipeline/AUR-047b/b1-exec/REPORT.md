# B1 / AUR-047b — journaled executor, HEAD identity check, audit re-download, admission, missing-message fetch

Run: 2026-12-09 07:11–07:18 UTC. Authority: `Aurora_Data_v3/tasks/OVERNIGHT/CLAUDE_REPLIES.md` lines 41–52 (04:25Z admission standard a–e) and 86–95 (06:45Z §2.8 amendment, Leonardo authorization 2026-12-08 01:40 EST via Claude), recorded in `DECISIONS.md` (2026-12-09T07:00Z entry). Budget: ≤ 2,000,000,000 bytes of NEW transfer; HEADs logged, not charged. Prior AUR-047b transfer: **unknown; local evidence 2.25 GB** (2,248,470,566 bytes on disk).

## Outcome

| Item | Result |
|---|---|
| Mock-server tests | **15/15 passed** (`test_output.txt`, exit 0, network-outbound denied except localhost) |
| HEADs, one per quarantined object | 2,434/2,434 `200`; **2,434 identity matches** (ETag, Content-Length, Last-Modified vs archived listing); **0 mismatches**; `x-amz-version-id` **absent on all 2,434** (bucket unversioned; recorded as `ABSENT`); 21 HEAD connection resets retried |
| Audit re-download (seed 20261206) | **122/122 SHA-256 matches**, 101,717,142 body bytes, 0 retries |
| Admission | `admission_manifest.jsonl` written, 2,434 rows, SHA-256 `8e71e27de8300a0bbef4f4abff5cbdfb37fa17235ae92d3456bf75404db63646`; provenance `local_bytes_decode_verified + audit_redownload_match(122, seed 20261206); original transfer receipt lost`. Original quarantined files were not moved or modified (re-hashed at admission). |
| Missing planned messages (AWS era) | 95 lacked admitted bytes → **75 fetched + decode-validated**, **20 `missing_index`** (.idx and GRIB both HEAD 404), 0 `missing_field`, 0 transport failures, 0 validation failures |
| Older-cycle fallback (extend.py rule, ≤24 h) | 40 candidate messages probed → all 40 `missing_index` (HEAD 404); no window rescued |
| **Total new bytes charged (journal)** | **176,874,794** (body bytes received 167,575,220 + 9,299,574 conservatively charged for 2 GET attempts reset before any status; both retried OK). Remaining: 1,823,125,206 |

Charged by phase: audit 101,717,142; missing-message .idx + ranges 75,157,652 (.idx 3,055,024; GRIB ranges 62,803,054; reset reservations 9,299,574).

## Coverage (plan.csv: 3,134 windows × 5 leads × 3 delays = 47,010 cases; 6,765 unique planned messages deduped by source/cycle/hour)

Coverage is identical across leads (30/60/90/120/180) and delays (180/210/240) within every year; full year×lead×delay and year×lead tables are in `coverage.md`.

| Year | Windows | Windows fully admitted (all 5 leads × 3 delays) | Cases (window×lead×delay) | Cases admitted | Cases missing | Planned msgs | Msgs admitted | Msgs missing | Missing reason |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 2014 | 57 | 0 | 855 | 0 | 855 | 130 | 0 | 130 | pre-AWS (NCAR not fetched; out of NOAA-AWS scope) |
| 2015 | 255 | 0 | 3825 | 0 | 3825 | 570 | 0 | 570 | pre-AWS (NCAR not fetched; out of NOAA-AWS scope) |
| 2016 | 522 | 0 | 7830 | 0 | 7830 | 1146 | 0 | 1146 | pre-AWS (NCAR not fetched; out of NOAA-AWS scope) |
| 2017 | 430 | 0 | 6450 | 0 | 6450 | 902 | 0 | 902 | pre-AWS (NCAR not fetched; out of NOAA-AWS scope) |
| 2018 | 174 | 0 | 2610 | 0 | 2610 | 349 | 0 | 349 | pre-AWS (NCAR not fetched; out of NOAA-AWS scope) |
| 2020 | 68 | 0 | 1020 | 0 | 1020 | 138 | 0 | 138 | pre-AWS (NCAR not fetched; out of NOAA-AWS scope) |
| 2021 | 61 | 51 | 915 | 765 | 150 | 145 | 125 | 20 | AWS object absent: .idx and GRIB HEAD 404 |
| 2022 | 96 | 96 | 1440 | 1440 | 0 | 218 | 218 | 0 | — |
| 2023 | 282 | 282 | 4230 | 4230 | 0 | 602 | 602 | 0 | — |
| 2024 | 766 | 766 | 11490 | 11490 | 0 | 1646 | 1646 | 0 | — |
| 2025 | 423 | 423 | 6345 | 6345 | 0 | 919 | 919 | 0 | — |
| **All** | 3134 | 1618 | 47010 | 24270 | 22740 | 6765 | 3510 | 3255 | |
| **2021–2025 (AWS era)** | 1628 | 1618 | 24420 | 24270 | 150 | 3530 | 3510 | 20 | |

Missing reasons: 2014–2020 messages need NCAR (AWS `noaa-gfs-bdp-pds` begins 2021-01-01); NCAR is outside the public-NOAA-AWS scope of this task, so these remain the accepted pre-AWS gap (22,590 cases). 2021: 20 messages in 10 windows (2021-01-03 … 2021-03-19) are absent from AWS (HEAD 404 on both .idx and GRIB; consistent with the prior listing-based finding) and no older cycle within 24 h exists either (150 cases).

Admission routes for the 3,510 admitted AWS-era messages: B1 admission (audit match) 2,434; AUR-040 verified receipts 926; AUR-047b checkpoint journaled receipts 75; B1 new journaled fetch 75. Every admitted file used for coverage was re-hashed against its manifest SHA-256 before tabulation.

## Executor (`b1exec.py`)

SQLite journal (`journal.sqlite`; rollback journal, `synchronous=EXTRA`, `fullfsync`): a reservation row is committed before every request and the receipt (UTC start/end, URL, exact request headers, status, response headers, body bytes, SHA-256, disposition, charge) is committed before the worker's next request. Worst case (`read limit + 1 + 4 MiB socket slack`) is reserved before each GET and refused if it would exceed the cap; clean-EOF bodies are charged at bytes received, anything else (abort, oversize, reset, kill) at the full reservation; interrupted reservations stay charged on restart. ≤4 parallel requests, ≤3 retries per item (counted across restarts), exponential backoff, no redirects. Range GETs send exact `Range` + `If-Match` (archived ETag) and require 206, exact inclusive `Content-Range` with object length, exact `Content-Length` and received count; a 200 is rejected and charged. TLS uses the system default context with verification on (certifi not installed in the venv; not needed). User-Agent is the exact extend.py string. Missing-message validation: `finish_acquisition.validate_grib` (framing, tcc %, instant, entire atmosphere, reference & valid time) plus Ni=1440, Nj=721, regular_ll, 0.25°, endStep = forecast hour, 1,038,240 decoded values.

## Deviations and limits

- **One HEAD was issued before the tests ran** (TLS connectivity check at ~07:03Z on `gfs.20211104/12/atmos/gfs.t12z.pgrb2.0p25.f010`, status 200, 0 body bytes). It predates the journal and is logged in `preflight_head_log.jsonl`. No GET was issued before the tests passed.
- Dry-run note: the theoretical worst case if all 4 attempts of all 122 audit items were charged at full reservation (2,453,689,408) exceeds the cap; the reservation guard would stop first. Not reached.
- Current HEAD/audit matches do not reconstruct the lost original transfer receipts or establish historical availability (the frozen 240-min fixed-delay rule governs availability).
- No git operations; no Aurorasaurus labels touched; latest fetched cycle 2025-07-31T18Z; no credentials, login or terms.

## Files (all in `AUR-047b/b1-exec/`)

`b1exec.py`, `test_b1exec.py`, `sandbox.sb`, `test_output.txt`, `dryrun.txt`, `preflight_head_log.jsonl`, `journal.sqlite`, `journal_export.jsonl`, `journal_summary.json`, `heads.jsonl`, `head_summary.json`, `audit_results.jsonl`, `audit_summary.json`, `admission_manifest.jsonl`, `data/` (75 `.grib2` + 75 `.idx`, `data/manifest.jsonl` with 135 message dispositions), `coverage.md`, `coverage_summary.json`, `coverage_cases.csv`, `coverage_messages.csv`, `run.log`, `REPORT.md`, `SHA256SUMS`.

Commands: `python b1exec.py dryrun | heads | audit | admit | missing | coverage | export` with `AUR040_ROOT=/Users/leo/Aurora_Data_v3` and `/Users/leo/Aurora_Data_v3/.venv/bin/python` (Python 3.13.18, ecCodes 2.50.0); UTC intervals in `run.log`.
