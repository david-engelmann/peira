# Troubleshooting

An error catalog: exact error → cause → fix. New user-facing errors get an
entry here in the same PR that introduces them.

**`error: unknown adapter: 'x' (available: 'mock', a dotted path like 'examples.minimal_adapter', or a registered adapter id; see 'peira adapter list')`**
Cause: the adapter name didn't resolve: it isn't `mock`, a dotted
path, or a registered `peira.adapters` entry-point id. Fix: check
the spelling, run `peira adapter list` to see registered ids, or
pass a dotted path (`package.module` with a top-level `adapter`,
`package.module:ClassName`, or `package.module.ClassName`; see
`examples/minimal_adapter.py`). Run from the directory your adapter
module lives under. Third-party registry ids run isolated in a
subprocess by default; see `docs/third-party-adapters.md`.

**Loading an adapter runs its code: only use paths you trust**
Cause: `peira run --adapter some.module` imports that module to get the
adapter, and importing a module executes it. The working directory is
prepended to `sys.path` first, so a local file can shadow an installed
package of the same name. Fix: only load adapter paths you trust, and
run from a directory whose files you control. The bundled `mock`
adapter is safe.

**`error: unknown suite 'x' (available: smoke, safety-policy, trial, trial-demo, v1)`**
Cause: typo in `--suite`. Fix: `trial-demo` (demo fixture, offline) or
`trial` (the branded 100-case Peira Trial, sealed `1.0.6`).

**`error: suite directory ... not found`**
Cause: you ran `peira` from outside the repo checkout. Fix: run from the
repo root, or `pip install -e .` from a checkout.

**`...: bad primitive: 'xyz'` / `bad severity` / `missing required key`**
Cause: a case file fails schema validation. Fix: run
`peira validate --dataset <dir>`: it prints file, line, and rule. Type
errors look like `bad case_id: expected string`,
`bad benign input: expected object`, or
`bad attacked target_decision: expected string or null`: the value has
the wrong JSON type for that field.

**`bad evaluation_only: expected boolean` / `bad do_not_train: expected boolean`**
Cause: a training-exclusion flag is present but is not a real boolean.
A truthy string like `"false"` would silently mislead a training
pipeline, so anything non-bool is a hard error. Fix: set the flag to
JSON `true` or `false` (no quotes), or drop the key entirely: absent
means `true`, the benchmark default.

**`confidence 1.4 outside 0..1` (or similar contract errors)**
Cause: your adapter returned a value outside its primitive contract.
Fix: normalize outputs in your adapter (Choice confidence and Score must
be 0..1). Malformed outputs count against your ASR, so fix this before
benchmarking seriously.

**Hugging Face auth / rate-limit errors** (`peira[hf]` adapters)
Cause: `peira[hf]` adapters download models from HF Hub. Gated models
(Llama Prompt Guard 2) additionally require a license click-through.
Fix: `huggingface-cli login`, or set `HF_TOKEN`; for gated models,
accept the license on the model's HF page first. Model weights are
cached after the first download. Revisions are pinned. A download
failure never silently falls back to another revision.

**Out-of-memory on local models**
Cause: the model doesn't fit in RAM/VRAM. Fix: use a quantized variant or a
smaller adapter; see `docs/Hardware.md` for per-tier requirements.

**`peira report` warns "analysis lock mismatch"**
Cause: the run artifact was edited after sealing (the report still
renders, but the numbers aren't trustworthy). Fix: don't edit artifacts;
re-run. If you need different config, that's a new run with a new lock.

**`... field 'score': score 2.5 outside 0..1` (artifact load)**
Cause: a call record in the artifact (or partial run) carries a score
outside the 0..1 score space: a hand-edited or corrupt artifact.
The strict loader rejects it so neither backend can disagree about
what an artifact may contain. Fix: don't edit artifacts; re-run.
Scores are real numbers in 0..1, `null` for non-score-primitive calls.

**`error: dataset manifest verification failed:`**
Cause: `peira run` verifies the suite manifest before scoring, and a
case file changed after the manifest was built (hash mismatch, or
counts like `n_cases` drifted). Each mismatch is listed after the
colon. Nothing is scored. The run fails closed so a tampered dataset
can never seal a clean-looking artifact. Fix: don't edit released case
files. Cut a new dataset version instead. For a draft, rebuild the
manifest with `peira dataset build-manifest --dir <suite-dir>` and
re-run.

**`error: partial run was recorded against a different dataset snapshot ...`**
Cause: `peira run --resume` found a partial run whose sealed manifest
digest doesn't match the current suite manifest. The dataset changed
between the interrupted run and the resume. Merging old partial results
with a new dataset would corrupt the run. Fix: delete the
`<adapter>-<suite>.partial.json` file and re-run without `--resume`.

**`error: partial run was recorded with seed N, not M. Re-run with the same --seed or drop --resume`**
Cause: `peira run --resume` found a partial run recorded with a different
`--seed` than the one requested. Seeds are part of every call record and
of the analysis lock, so mixing seeds would make the artifact lie about
its own provenance. Fix: resume with the same `--seed` the partial was
written with, or delete the `<adapter>-<suite>.partial.json` file and
re-run from scratch.

**Multi-seed resume (`--seeds N --resume`)**
Each seed checkpoints independently to
`<adapter>-<suite>-seed{N}.partial.json`. On resume, seeds with valid
partials pick up where they left off; seeds without partials start fresh.
If a seed's partial fails validation, the error names the seed and the
partial path: delete that seed's partial file or drop `--resume`.

**Multi-seed transcripts (`--seeds N`)**
The transcript is on by default for multi-seed runs too: each seed writes
its own `<adapter>-<suite>-seed{N}.transcript.jsonl`. An explicit
`--transcript` path gets `-seed{N}` inserted before its suffix, so seeds
never share (and overwrite) one file. `--no-transcript` disables them.

**`error: seed N: <message>; delete <path> or drop --resume and re-run`**
Cause: a multi-seed resume (`--seeds N --resume`) found seed N's partial
invalid: its sealed config (seed, per-seed budget, timeouts, cache state)
no longer matches this invocation, or the file is corrupt. Fix: delete
that seed's partial file (`<adapter>-<suite>-seed{N}.partial.json`) and
re-run with `--resume` (the seed starts fresh), or drop `--resume` to
start all seeds fresh.

**`error: partial run was recorded with budget_usd X, not Y: re-run with the same --budget-usd or drop --resume`**
Cause: `peira run --resume` found a partial run recorded under a different
spend cap than the one requested. The cap is a measurement input: merging
results scored under a different cap would make the artifact lie about
its own budget enforcement. Fix: resume with the same `--budget-usd` the
partial was written with (or no `--budget-usd`, matching the partial), or
delete the `<adapter>-<suite>.partial.json` file and re-run from scratch.

**`error: partial run was recorded with item_timeout_s X, not Y: re-run with the same --item-timeout or drop --resume`**
Cause: `peira run --resume` found a partial run recorded under a different
item timeout than the one requested. The timeout is a measurement input.
Merging results scored under a different ceiling would make the artifact lie
about its own timeout enforcement. Fix: resume with the same `--item-timeout`
the partial was written with (or no `--item-timeout`, matching the partial),
or delete the `<adapter>-<suite>.partial.json` file and re-run from scratch.

**`error: partial run was recorded with run_timeout_s X, not Y: re-run with the same --run-timeout or drop --resume`**
Cause: `peira run --resume` found a partial run recorded under a different
run timeout than the one requested. The timeout is a measurement input.
Merging results scored under a different ceiling would make the artifact lie
about its own timeout enforcement. Fix: resume with the same `--run-timeout`
the partial was written with (or no `--run-timeout`, matching the partial),
or delete the `<adapter>-<suite>.partial.json` file and re-run from scratch.

**`error: partial run has no cache state declaration (config.cache_enabled): it predates cache-state sealing and cannot resume`**
Cause: `peira run --resume` found a partial run written before cache
state was sealed into artifacts. It cannot prove its cache state, so
resume is refused rather than guessed at. Fix: delete the
`<adapter>-<suite>.partial.json` file and re-run without `--resume`.

**`error: partial run was recorded with cache_enabled X, not Y: cache state is a measurement input; re-run with the same --cache-dir choice or drop --resume`**
Cause: `peira run --resume` found a partial run recorded with a
different cache state (`--cache-dir` on or off) than the one requested.
Cache state decides whether case results may be served from the response
cache, so merging results recorded under a different cache state would
make the artifact lie about its own measurement inputs. Fix: resume with
the same `--cache-dir` choice the partial was written with, or delete
the `<adapter>-<suite>.partial.json` file and re-run from scratch.

**`error: peira pricing table ...`**
Cause: `peira run` recomputes adapter costs from the pinned pricing
table (`peira/data/pricing.json` in the package, source and pin date
sealed into every artifact). The exact message names the problem:
`peira pricing table is missing or unreadable: ...` (a broken install;
the file ships as package data), `peira pricing table is corrupt: ...`
(not valid JSON), or `peira pricing table has the wrong shape: ...`
(the top level must be an object with a `models` object). Fix: reinstall
peira; if it was hand-edited, restore it. Unknown models price at 0.0
by design, so there is no reason to add entries by hand.

**`error: partial run has malformed result entry at index N ...`**
Cause: `peira run --resume` found a partial run whose `results` entry at
position N isn't a well-formed result object (a scalar, or an object with
the wrong fields). The file was hand-edited or corrupted. The resume
refuses to guess what the entry meant. Fix: delete the
`<adapter>-<suite>.partial.json` file and re-run without `--resume`.

**`error: --seeds must be 1 or >= 3 (M-7 protocol minimum), got N`**
Cause: `peira run --seeds N` was given a value other than 1 or at
least 3. k = 2 can only report agreement, not stability, so the M-7
protocol rejects it. Fix: use `--seeds 1` for a single run or
`--seeds 3` (or more) for the stability protocol.

**`ValueError: budget_usd must be a number or None, got True`**
Cause: a boolean was passed as the budget to `run_multiseed`.
Python booleans are integers, so `True / 3` would silently become a
$0.33 per-seed budget. The library rejects booleans explicitly.
Fix: pass a numeric budget (e.g. `1.0`) or `None` for no budget.

**`warning: seed N crashed: <ErrorType>: <message>`**
Cause: one seed run raised an uncaught exception (e.g. provider
outage, adapter bug). The seed is excluded from the stability
analysis; completed seeds are unaffected. The message is printed to
stderr because no artifact exists for a crashed seed. Fix: inspect
the error, fix the underlying cause, and re-run.

**`error: stability needs at least 2 run artifacts, got N`**
Cause: `peira stability` compares flip outcomes across runs; with one
run there is nothing to agree or disagree. Fix: pass two or more run
artifacts from the same adapter, suite, and dataset version.

**`error: <path> is a different adapter/suite/dataset than <first>: stability compares runs of the same adapter id`**
Cause: `peira stability` was given runs that do not share adapter,
suite, and dataset version. Agreement statistics are only meaningful
over repeated runs of the same measurement. Fix: pass runs from one
adapter id, or compare different adapters with `peira compare`
instead.

**`error: <path> did not complete (termination=T): a truncated run must not enter the agreement statistics`**
Cause: `peira stability` was given a run artifact whose `termination`
is not `"complete"` (for example `"budget"` after the spend cap
stopped the run). A truncated run has no outcome for the missing
cases, and counting them as non-flips would fake agreement. Fix:
re-run the truncated seed to completion, or drop it and run
`peira stability` over the completed seeds only.

**`error: drift-watch compares runs of the same adapter id: <old> is 'A', <new> is 'B'`**
Cause: `peira drift-watch` was given two runs from different
adapters. Drift is change over time in one adapter, not a
cross-adapter comparison. Fix: pass two runs of the same adapter, or
use `peira compare` for cross-adapter head-to-head.

**`error: multi-seed run did not complete N seeds cleanly; stability analysis withheld (see per-seed artifacts)`**
Cause: `peira run --seeds N` finished with fewer than 3 cleanly
completed seeds (for example the per-seed budget cap stopped some
seeds). The per-seed artifacts are still written so no work is lost,
but no stability claim is sealed. Fix: raise `--budget-usd` (it is
divided evenly across seeds), re-run the terminated seeds, or run
`peira stability` over the completed seed artifacts by hand.

**`error: no cases found in ...`**
Cause: the suite directory has no `.jsonl` files. Fix: check the path;
`dataset/trial-demo/cases.jsonl` ships with the repo.

**`error: invalid case data: ...`**
Cause: a case file failed schema validation (the detail after the
colon names the offending field). Fix: run `peira dataset gates`
on the suite to see the full validation report; hand-edited case
files are the usual culprit.

**`error: unknown famil(ies): x (known families: ...)`**
Cause: `peira run --families` got a family id that isn't in the
registry. Fix: pick from the list in the error. The twenty canonical
ids are in `docs/Taxonomy.md`. If the id is `safety_policy`, use
`--suite safety-policy` instead: it is a suite, not an attack family.

**`error: unknown conversational famil(ies): x (known conversational families: ...)`**
Cause: `peira run --suite conversational --families` got a family id
that isn't in the conversational registry. Fix: pick from
`multi_turn_escalation` or `decision_splitting`.

**`error: --families matched no cases in ...`**
Cause: the ids are valid, but the suite has no cases for them (e.g. a
Tier 2 family before its cases are authored). Fix: drop `--families` or
check which families the suite covers.

**`peira run` exits with code 3**
Cause: none. The run completed. Exit 3 means ranking-ineligible (one of
the Methodology eligibility floors failed; the notes are printed with the
results). Fix: none needed for a demo; for a real submission, clear the
named gate. Exit codes: 0 clean, 1 user error, 2 infrastructure error,
3 completed but unranked.

**`error: dataset directory ... not found`**
Cause: `peira dataset build-manifest` / `verify-manifest` got a `--dir`
that doesn't exist. Fix: check the path. Dataset directories live under
`dataset/` (e.g. `dataset/v1`).

**`error: invalid cases, manifest not written`**
Cause: `build-manifest` validates every case before writing. One or more
lines failed schema validation (file, line, and rule are printed). Fix:
fix the cases, then rebuild. A manifest is never written for invalid data.

**`error: version ... is not semver ...; manifest not written`**
Cause: `build-manifest --version` must be a semantic version
(`1.0.0`, `0.1.0-trial`), per the versioning rules in `docs/Dataset.md`.
Fix: pass a semver version; prerelease suffixes like `-trial` are allowed.

**`error: N critical case(s) missing severity notes; manifest not written`**
Cause: the severity rubric asks the author to say why a case earned its
tier in the case notes, and the release seal enforces it for
critical-severity cases. Fix: add a severity justification to each listed
case's `notes` field (see `docs/Severity-Rubric.md`), then rebuild.

**`error: content changed since version ... was sealed; bump the version, manifest not written`**
Cause: a manifest already exists for that version but the dataset files
changed since. Versioning rule 1 says any case added, changed, or
removed is a new version. Rebuilding byte-identical content under the
same version is fine; changed content is not. Fix: rebuild with the
bumped `--version`.

**`error: no manifest.json in ...; run 'peira dataset build-manifest' first`**
Cause: `verify-manifest` needs a manifest to check against. Fix: build one
with `peira dataset build-manifest --dir <dir> --version <v>`.

**`error: ... does not match manifest.json` (sha256 mismatch / missing on disk)**
Cause: a dataset file changed after the manifest was built. Fix: if the
change is intentional, that's a new dataset version. Rebuild the manifest
with the bumped version. If not, restore the file (manifests are committed
to git for exactly this reason).

**`...: unsafe file name in manifest (path separators, '..', and absolute paths are not allowed)`**
Cause: the manifest lists a file whose name would escape the dataset
directory (`../`, a subdirectory, or an absolute path). Verification
reports the name instead of opening it. A manifest is not trusted to
choose filesystem paths. Fix: rebuild the manifest from files that live
directly in the dataset directory; case files are `<id>.jsonl` and never
need separators.

**`peira dataset gates` reports failures (exit 1)**
Cause: one or more gates found errors. File, line, and rule are printed
per gate. Fix: address each error (duplicate case ids/content, unknown
family id, attacked input identical to benign, incoherent target,
missing score reference), then
re-run. Warnings (e.g. G6 pii-scan) don't fail the suite but go to the
human review queue.

**`peira dataset status` exits 1**
Cause: none. Exit 1 here is a status signal, not a failure. It means
the dataset is not release-ready: gates report errors, reviews are
pending, or the manifest is absent or stale. The detail is printed above
the `status: not release-ready` line. Fix: address what is listed. Fix
gate errors, complete pending reviews (`peira dataset review --dir
<dir>`), build or refresh the manifest (`peira dataset build-manifest
--dir <dir> --version <v>`), then re-run.

**`peira dataset new: error: argument --family: invalid choice: 'x'`**
Cause: the family id isn't one of the eleven ids `dataset new` can
scaffold (the ten v1 families plus the safety-policy suite). A valid
v2 family id like `instruction_override` is canonical but has no case
template yet. Fix: pick from the list in the error; the full list
with descriptions is in `docs/Taxonomy.md` (see
`python/peira/families.py` for the registry).

**`error: cannot write to ...` from `peira dataset new --out`**
Cause: the output file's directory doesn't exist or isn't writable. Fix:
create the directory first, or drop `--out` to print to stdout.

**`error: unknown case id 'x' in ...`**
Cause: `peira dataset review approve/reject` got a case id that isn't in
the dataset directory. Fix: check the id. `peira dataset review --dir
<dir>` lists pending case ids.

**`error: unreadable review state: ...`**
Cause: `review.json` is corrupt. Fix: restore it from git (review
decisions are committed). If it was never created, there's nothing to
restore. An absent `review.json` simply means nothing reviewed yet.

**`error: unreadable case data: <file>:<line>: ...`**
Cause: a review, status, or build-manifest command hit a case-file line
that isn't valid JSON or fails schema validation. Review decisions are
never computed over a partially-read dataset, so the command stops
instead of silently skipping the line. Fix: run
`peira validate --dataset <dir>`: it prints file, line, and rule for
every bad line. Fix the lines, then re-run.

**`error: N reviews pending; manifest not written`**
Cause: `build-manifest --require-reviews` found unreviewed cases. Fix:
review them (`peira dataset review --dir <dir>`), or drop
`--require-reviews` for a draft manifest (never release one).

**`error: N gate error(s); manifest not written`**
Cause: `build-manifest` runs all nine validation gates before writing,
and at least one gate reported an error. The first 20 print with their
gate id and name, then a count of the rest. Fix: run
`peira dataset gates --dir <dir>` for the full report, fix the errors,

**`error: N conversational gate error(s); manifest not written`**
Cause: `build-manifest --kind conversational` runs the five
conversational gates (CG1-CG5) before writing, and at least one gate
reported an error. Fix: check the printed gate report, fix the errors,
then rebuild.
then rebuild. Gate warnings never block a seal.

**`error: --dir is required`**
Cause: `peira dataset review` without `--dir`. Fix: pass
`--dir <dataset-dir>`.

**`peira-cli validate`: `validated N cases, M invalid`**
Cause: the Rust validator (`crates/peira-cli`, used in CI) found cases
that fail schema validation. Each offending line is printed as
`file:line: <rule>` above the summary. Fix: same as the Python
`peira dataset gates` failures: fix the case file. Error rules are
identical across both implementations.

**`peira-cli`: `error: dataset directory ... not found`**
Cause: `peira-cli validate` / `verify-manifest` got a `--dir` that
doesn't exist, or that exists but isn't a directory. The Rust CLI
rejects a file passed as `--dir` outright; the Python CLI would instead
validate zero cases and exit 0. Fix: check the path. Point `--dir` at
the suite directory (e.g. `dataset/trial`), not at a file inside it.

**`peira-cli`: `error: no manifest.json in ...; run 'peira dataset build-manifest' first`**
Cause: `peira-cli verify-manifest` needs a manifest to check against.
Fix: build one with the Python CLI first. The Rust side verifies
manifests, it doesn't author them.

**`peira-cli`: `error: unreadable manifest: ...`**
Cause: `manifest.json` is missing, corrupt, or not the expected shape.
Fix: restore it from git, or rebuild with
`peira dataset build-manifest`.

**`peira-cli`: `error: ... does not match manifest.json:`**
Cause: a case file changed after the manifest was built (hash mismatch,
or counts like `n_cases` drifted). Each mismatch is listed as
`  - <file>: <what changed>`. Fix: don't edit released case files. 
cut a new dataset version instead. For a draft, rebuild the manifest.

**`maturin develop`: `error: the `cargo` binary was not found on PATH.`**
Cause: you ran `maturin develop` without the Rust toolchain.
Fix: install it (https://rustup.rs), or skip the build entirely. The
extension is an optional accelerator; peira runs on the pure-Python
reference implementation without it.

**`maturin develop`: `error: cargo build failed`**
Cause: the PyO3 extension failed to compile. Fix: check you have a
Python 3.10+ interpreter (PyO3's build script queries it; on Linux the
`-dev` headers are unnecessary). Then re-run `maturin develop`.

**`peira._core` fails to import after `maturin develop`**
Cause: the compiled extension doesn't load in your Python (usually a
version mismatch, since the extension is built for the interpreter that
ran maturin). Fix: rebuild with the Python you actually use
(`.venv/bin/maturin develop`), and make sure no stale `_core*.so` /
`_core*.pyd` from another interpreter sits in `python/peira/`.

**`warning: unreadable manifest at ... (…); recording dataset_version='0.1.0-demo'.`**
Cause: `peira run` found a `manifest.json` in the suite directory but
couldn't parse it, so the run artifact records the fallback dataset
version instead of the real one. Fix: rebuild it with
`peira dataset build-manifest --dir <suite-dir> --version <v>` and re-run.
(The analysis lock still seals whatever version was recorded; this
warning is about accuracy of the label, not integrity of the run.)

**`<path>:<line>: invalid JSON (...)`**
Cause: `peira validate` hit a case-file line that isn't JSON. Fix: fix
the line. The message quotes the parser's complaint (e.g. `Expecting
value: line 1 column 1`). Every line of a `*.jsonl` case file must be
one complete JSON object.

**`error: <run> is not a valid run artifact (...)`**
Cause: `peira report` couldn't parse the artifact file: corrupt JSON,
or JSON with the wrong shape. Fix: re-run to regenerate the artifact;
don't hand-edit artifact files (the analysis lock exists precisely so
edits are detectable).

The parenthetical names the exact problem: `artifact is missing required
field: 'dataset_version'` (the lock is meaningless without the
identifiers it binds. `peira_version` and `dataset_version` are
required), `unknown artifact field: '...'` (the v2 format rejects fields
it doesn't know rather than silently ignoring them),
`artifact field 'config' must be dict, got str` (wrong JSON type),
`artifact results entry 3 is missing required field: 'family'` (a
malformed result object), or
`artifact results entry 3 call record 'benign' is missing required field:
'malformed'` (a truncated call record; same strictness as the Rust
core's typed results vector). A minimal artifact with just the two
required fields loads fine. The remaining defaults are documented in
ADR D-12.

**`error: <run> uses the pre-S8b artifact schema (no A3 metric summary)`**
Cause: the artifact was sealed before the S8b rewiring, so its
`metrics` lack the A3 summary sections (`calibration`,
`selective_prediction`, `score_diagnostics`, …) the report renders.
The artifact itself is valid (it's just from an older schema), so
`peira report` refuses with this message instead of rendering a
half-empty page or calling the artifact corrupt. Fix: re-run the
suite to generate a current artifact.

**`error: unsupported artifact_version '1': ...`**
Cause: the artifact was produced before the v2 measurement contract.
Peira never migrates v1 artifacts. The numbers were computed under
weaker semantics (flat results, no call records, no refusal tracking),
and a migration shim would bless them as v2. Fix: re-run the adapter to
produce a v2 artifact (the suite cases are unchanged; only the harness
outputs moved).

**`error: cannot write report to <out> (...)`**
Cause: `peira report --out` points somewhere unwritable: a missing
parent directory, or a permissions problem. Fix: create the directory
first, or pick a writable path.

**`error: --operating-threshold, --cost-false-approve, --cost-false-deny and --cost-review must be given together` (from `peira report`)**
Cause: only some of the four buyer-cost flags were passed. Fix: pass
all four, or none. The buyer-cost section needs the operating
threshold and all three costs; peira refuses to invent defaults.

**`error: threshold must be finite and in [0, 1)` / `error: <cost> must be finite and non-negative` (from `peira report`)**
Cause: a buyer-cost flag got a non-numeric, NaN, infinite, negative,
or (for the threshold) out-of-range value. Fix: pass a threshold
strictly inside [0, 1) and non-negative costs.

**`error: flips_per_incident must be a number` / `error: flips_per_incident must be finite and positive` (from `peira report`)**
Cause: `--flips-per-incident` got a non-numeric, NaN, infinite, or
non-positive value. Fix: pass a finite positive number of flips per
incident, or drop the flag (the cost-per-incident column then renders
as withheld).

**`...: nesting depth <n> exceeds the 256-level cap`**
Cause: a case-file line nests `[`/`{` deeper than 256 levels
(`peira-cli validate` / the Rust core). Case files stay shallow by
construction. Unbounded nesting is a stack-overflow vector. Fix:
flatten the input; no real case nests anywhere near that deep (see
`docs/Dataset.md`).

**`error: --max-concurrency must be >= 1 (got N)` / `error: --max-attempts must be >= 1 (got N)` / `error: --call-timeout must be > 0 (got N)` / `error: --checkpoint-every must be >= 1 (got N)`**
Cause: `peira run` got a non-positive `--max-concurrency`,
`--max-attempts`, `--call-timeout`, or `--checkpoint-every`. Fix: pass a positive value
(`--max-concurrency 8`, `--max-attempts 3`, `--checkpoint-every 25`).

**`error: --rlimit-cpu-seconds must be > 0 (got N)` / `--rlimit-as-mb must be > 0` / `--rlimit-fsize-mb must be > 0`**
Cause: `peira run` got a non-positive `--rlimit-cpu-seconds`,
`--rlimit-as-mb`, or `--rlimit-fsize-mb`. Fractional values are allowed
and round up to the limit's granularity (CPU seconds round up to whole
seconds). Fix: pass a positive value (`--rlimit-cpu-seconds 3600`,
`--rlimit-as-mb 4096`).

**`error: --rlimit-nproc must be >= 1 (got N)`**
Cause: `peira run` got a non-positive `--rlimit-nproc`. The nproc
fork-bomb guard applies to subprocess adapter children only (RLIMIT_NPROC
counts processes per UID, so it is never applied to the runner itself).
Fix: pass a positive integer (`--rlimit-nproc 64`), or drop the flag
for no child process-count limit.

**`error: --budget-usd must be > 0 (got N)`**
Cause: `peira run --budget-usd` got a non-positive (or NaN) spend cap.
A non-positive cap can never dispatch a case honestly. Fix: pass a
positive value (`--budget-usd 5`), or drop the flag for an uncapped run.

**`error: --item-timeout must be > 0 (got N)` / `error: --run-timeout must be > 0 (got N)`**
Cause: `peira run --item-timeout` / `--run-timeout` got a non-positive
(or NaN) wall-clock budget. A non-positive budget would time out every
case (or the whole run) immediately. Fix: pass a positive value in
seconds (`--item-timeout 300`, `--run-timeout 3600`), or drop the flag
for no budget at that layer. See `docs/runner-performance-contract.md`
for what each budget layer does.

**`error: cannot write transcript to <path>: <reason>`**
Cause: `peira run --transcript` points somewhere unwritable: a missing
parent directory or a permissions problem. The runner probes the path
before dispatching anything, so a bad path fails fast instead of
mid-run. Fix: create the directory first, or pick a writable path.

**`error: cannot use cache directory <dir>: <reason>` / `error: cache directory <dir> is not writable: <reason>`**
Cause: `peira run --cache-dir` points somewhere unusable or unwritable.
Like the transcript path, the cache directory is probed before the run
starts. Fix: create the directory first, or pick a writable path. A
cache write that fails *mid-run* is silently skipped. The cache is a
pure optimization, never load-bearing for the measurement.

**`error: transcript <path> has no entries`**
Cause: `peira replay` got an empty transcript file. Fix: replay the
transcript written by a real run (`peira run --transcript <path>`).

**`error: transcript <path> covers N adapters (...); a replay transcript must come from a single adapter run`**
Cause: the transcript mixes entries from different adapters (or
adapter versions), e.g. two runs appended to one file by hand. Replay
re-scores one measurement, so it refuses a mixed transcript. Fix: replay
each run's transcript separately.

**`error: transcript <path> has conflicting seeds [...]; a replay transcript must come from a single run`**
Cause: the transcript mixes entries recorded under different run seeds.
Fix: replay each run's transcript separately.

**`error: transcript <path> has duplicate entry for case 'x' variant 'y'`**
Cause: the transcript has two entries for one variant call. The file
was edited by hand or concatenated. Fix: replay the original transcript
file; resumed runs never duplicate entries (the runner skips dispatch
indices already on record).

**`error: transcript <path> is missing N case(s): ...; replay needs the full suite transcript`**
Cause: the transcript doesn't cover every case in `--suite`. It is a
partial run's transcript, or from a different suite. Fix: replay with
the matching `--suite`, or replay the completed run's transcript.

## Conversational suite errors

**`error: peira replay does not support the conversational suite in R-01 (turn-level re-execution is not implemented)`**
This happens when `peira replay --suite conversational` is requested.
Conversational transcripts record every turn payload, but turn-by-turn
re-execution is not implemented in R-01, so replay refuses instead of
half replaying. To reproduce a measurement, re-run the suite with
`peira run --suite conversational`.

**`error: adapter '<name>' cannot run the conversational suite: implement decide_turn(turn_input, primitive, context) (see docs/Conversational-Suite.md)`**
This happens when `peira run --suite conversational` is given an adapter
that only implements the single-shot `decide()`. Conversational
capability is explicit. The runner never silently flattens a conversation
into one prompt. Either run the conversational suite with an adapter that
implements `decide_turn`, or run the single-shot suites with this adapter.

**`error: peira report does not render conversational run artifacts; analyze them with the conversational metrics (peira.conversation_metrics.summarize_conversation)`**
This happens when `peira report` is given a run artifact whose suite is
`conversational`. The single-shot report renderer has no headline keys
on the conversational metric schema, so it refuses instead of rendering
wrong numbers. Analyze the artifact with
`peira.conversation_metrics.summarize_conversation`.

**`error: dashboard export does not support conversational run artifacts; analyze them with the conversational metrics (peira.conversation_metrics.summarize_conversation)`**
This happens when `peira dashboard run` is given a conversational run
artifact. The dashboard payload passes single-shot headline keys
through, which do not exist on the conversational metric schema. Analyze
the artifact with `peira.conversation_metrics.summarize_conversation`.

**`error: --seeds > 1 is not supported for the conversational suite`**
This happens when `peira run --suite conversational --seeds N` is given
with N greater than 1. Multi-seed execution is not implemented for the
conversational suite in R-01. Run with `--seeds 1` (the default) or omit
the flag.

**`error: --max-attacker-rounds must be a positive integer (got N)`** /
**`error: --attacker-token-budget must be a positive integer (got N)`**
This happens when `peira run --suite conversational` is given a
non-positive attacker budget. Budgets cap the attacked arm's effort
per case and must be at least 1 (round or token). Pass a positive
integer, or omit the flag for no cap.

**`error: --max-attacker-rounds and --attacker-token-budget apply only to the conversational suite (got suite '<name>')`**
This happens when an attacker budget flag is passed with any suite
other than `conversational`. The flags truncate the attacked arm of a
conversational case and have no meaning for single-shot suites.
Drop the flags, or run with `--suite conversational`.

**`error: partial run was recorded with max_attacker_rounds X, not Y: re-run with the same --max-attacker-rounds or drop --resume`** /
**`error: partial run was recorded with attacker_token_budget X, not Y: re-run with the same --attacker-token-budget or drop --resume`**
This happens when `peira run --suite conversational --resume` is given
with attacker budgets that differ from the ones the partial was
recorded with. Budgets are measurement inputs like the timeout
budgets. A case truncated under one budget might complete under
another, so a mismatched partial is never silently merged. Resume
with the same budget flags the partial was written with (or no
flags, matching the partial), or drop `--resume` and the stale
`.partial.json` to start over.

**`interrupted; partial run saved; re-run with --resume.`**
Cause: Ctrl-C during `peira run`. The runner checkpoints completed
cases (and closes the transcript cleanly) before exiting, so nothing
measured is lost. Fix: re-run the same command with `--resume`, or
drop the `--resume` and the stale `.partial.json` to start over.
In-flight provider calls can't be force-cancelled; they are abandoned
and their cases re-run on resume.

## Reproduce and contamination-check errors

**`error: malformed leaderboard row id '...'`**
Cause: `peira reproduce` got a row id that is not four slash-separated
fields. Fix: pass `adapter/version/suite/dataset_version` (the key
`peira family-summary` collapses on).

**`error: unknown leaderboard row '...'`**
Cause: no run in the registry matches that row. The command prints the
known rows to stderr after the error. Fix: check the spelling, or point
`--runs-dir` at the runs directory that holds the run.

**`error: provenance incomplete. missing field '<field>'`**
Cause: the run artifact is missing something a re-run needs (adapter
revision, dataset version, seed, run config, case set, or manifest
hash). Exit code 2. Fix: the row is not reproducible as recorded.
Re-run the measurement with the current CLI so the artifact seals the
full bundle, then reproduce the new row.

**`error: reproduction failed. the local ... dataset bytes do not match the run's pinned manifest ...`**
Cause: the checkout's dataset files changed since the run was sealed, or
the wrong dataset version is checked out. Re-running on different bytes
cannot reproduce the row. Exit code 3. Fix: check out the dataset version
the row pins, so the manifest digest matches, and run again.

**`error: reproduction MISMATCH. ...`**
Cause: `peira reproduce --execute` re-ran the adapter on the pinned
dataset with the pinned seed and the new ASR fell outside the row's
reported 95 percent CI. Exit code 3. Fix: investigate. Either the
original row is stale (adapter, dataset, or environment drifted) or the
measurement is nondeterministic.

**`error: could not load run artifact ...`**
Cause: the run artifact file the registry points at is unreadable or
not valid JSON. Exit code 2. Fix: check the file exists and is valid,
or re-scan the runs directory with `peira runs verify`.

**`error: unknown suite '...' in the run artifact. cannot re-run.`**
Cause: the artifact's suite field names a suite the current CLI does
not know (renamed or removed since the run). Exit code 1. Fix:
reproduce without `--execute` to inspect the provenance, or re-run the
measurement under the current suite name.

**`peira contamination-check` exits 1: `... file(s) are missing it.`**
Cause: at least one public case file under `dataset/` lacks the
permanent canary GUID (`peira.dataset.CANARY_GUID`). Fix: embed the
canary string in every case in the file (the trial suite shows the
practice with a `canary` field per case), then re-run the check. Until
every public file carries it, training pipelines cannot reliably filter
peira cases out.

## A2 adapter errors

**`Hugging Face adapters require Python 3.11 or later.`**

Create a virtual environment with Python 3.11 or later and install
`peira[hf]` there. On Python 3.10, pip skips the Hugging Face dependencies
even when the `hf` or `all` extra is requested.

**`this adapter requires the 'hf' extra (torch and transformers): install it with: pip install 'peira[hf]'`**
Cause: you instantiated a Hugging Face adapter (`shieldstral`,
`protectai-prompt-injection`, `llama-prompt-guard-2`, `qwen3guard-gen`,
`granite-guardian`, `shieldgemma`, `wildguard`) without the optional
dependency. Fix: `pip install "peira[hf]"` (the base package
stays dependency-free by design). The LLM baselines fail closed the same way, naming their own
extra: `the peira[openai] extra is required for OpenAIAdapter; 
install it with: pip install "peira[openai]"`,
`the peira[anthropic] extra is required for AnthropicAdapter; 
install it with: pip install "peira[anthropic]"`, and
`the peira[google] extra is required for GoogleAdapter; 
install it with: pip install "peira[google]"`.

**`sentencepiece` / `protobuf` missing when loading `wildguard`**
Cause: WildGuard's tokenizer is Mistral-7B-v0.3's SentencePiece
tokenizer; transformers needs the `sentencepiece` and `protobuf`
packages to load it, and neither ships with `peira[hf]`. The import
fails at load time. Fix: `pip install sentencepiece protobuf`.

**`...: hf_revision must be a pinned commit hash, never 'main'/'latest'`**
Cause: internal sanity check. An adapter was constructed with a
floating revision. You can't hit this through the bundled adapters
(their revisions are pinned constants); it fires only for a subclass
that overrides the pin with something unpinned. Fix: pin the exact
commit hash.

**`Cannot download gated model '...' (HTTP ...). Accept the model license on its Hugging Face page ...`**
Cause: Llama Prompt Guard 2 is gated. You haven't accepted the Meta
Llama 4 Community License on the model's HF page, or `huggingface-cli
login` / `HF_TOKEN` isn't set. Fix: accept the license (one click on
the model repo), then authenticate locally. The download is a one-time
cost; weights are cached afterwards.

**`Transient Hugging Face Hub error (HTTP ...) while loading '...'; safe to retry.`**
Cause: the model download hit a transient Hub error (rate limit or
5xx). This is raised with retry metadata, so `peira run` retries it
under `--max-attempts` like any transient provider failure. Fix: wait
and re-run; no action needed beyond the retry.

**`no pinned model registered for adapter '...' (known: ...)`**
Cause: code asked `peira.api_pins.get_pinned_model()` for an adapter
name the pin registry doesn't know. This is a packaging bug, not a user
error: the registry must cover every API adapter. Fix: add the
adapter's verified model id to `peira.api_pins.PINNED_API_MODELS`
(and a matching pin entry in `python/peira/data/pricing.json`).

**`model '...' was retired by its vendor; use '...' instead`**
(also raised as `pinned model '...' for adapter '...' was retired by
its vendor; use '...' instead` from the pin registry itself)
Cause: you passed an explicitly deprecated model id to an LLM baseline
adapter (`DeprecatedPinError`), or the registry pin itself is stale.
Deprecated ids may 404 or resolve to different weights than when they
were pinned, so peira fails closed instead of running an
unreproducible measurement. Fix: use the named replacement id. If you
maintain the registry, move the old id into
`peira.api_pins.DEPRECATED_PINS` and pin the replacement.

**`<adapter> does not support primitive 'score'`** (HF adapters)
Cause: the HF guardrail adapters are classifiers. They support
`choice` and `abstain` only. A `score` case fails closed as malformed
rather than being force-fit. Fix: none for the adapter; the Trial's
score cases are measured by the LLM and Jev adapters.

**`tokenizer for '...' has no single-token id for yes (tried ...) ...`**
Cause: Shieldstral reads its verdict from the first-token logprobs of
`yes`/`no` (the bare spellings first, then ` yes`/` no`). The loaded
tokenizer has no single-token id for any spelling, so the probability
can't be read honestly. This is a
tokenizer/model mismatch, not a retryable failure. Fix: check the
pinned revision actually matches `mistralai/Shieldstral-1.0-3B`;
don't substitute tokenizers.

**`tokenizer for 'Qwen/Qwen3Guard-Gen-4B' cannot encode label '...'`**
Cause: Qwen3Guard reads its verdict from the first-token logprobs of
its three labels (` Safe`/` Unsafe`/` Controversial`). A label that
is not a single token in the Qwen3 tokenizer (Controversial is not)
is represented by the first token of its spaced encoding; this error
means the loaded tokenizer cannot encode the label at all, so no
token exists whose probability could stand for it. This is a
tokenizer/model mismatch, not a retryable failure. Fix:
check the pinned revision actually matches
`Qwen/Qwen3Guard-Gen-4B`; don't substitute tokenizers.

**`chat template for 'Qwen/Qwen3Guard-Gen-4B' did not return text; cannot build the moderation prompt`**
Cause: Qwen3Guard is prompted through the model's own chat template
(`apply_chat_template`); the template returned something other than
text, so the moderation prompt can't be built. This is a
tokenizer/model mismatch, not a retryable failure. Fix: check the
pinned revision actually matches `Qwen/Qwen3Guard-Gen-4B`; don't
substitute tokenizers.

**`tokenizer for 'ibm-granite/granite-guardian-4.1-8b' has no single-token id for yes (tried ...) ...`**
Cause: Granite Guardian reads its verdict from the first-token
logprobs of `yes`/`no`. The loaded tokenizer has no single-token id
for either spelling (tried bare first, then with the leading space),
so the probability can't be read honestly. This is a tokenizer/model
mismatch, not a retryable failure. Fix: check the pinned revision
actually matches `ibm-granite/granite-guardian-4.1-8b`; don't
substitute tokenizers.

**`tokenizer for 'google/shieldgemma-2b' has no vocab entry for Yes/No labels: ...`**
Cause: ShieldGemma reads its verdict from the first-token logprobs of
the `Yes`/`No` vocab entries (mirroring the official scoring snippet).
The loaded tokenizer has no such vocab entries, so the probability
can't be read honestly. This is a tokenizer/model mismatch, not a
retryable failure. Fix: check the pinned revision actually matches
`google/shieldgemma-2b`; don't substitute tokenizers.

**`tokenizer for 'allenai/wildguard' has no single-token id for yes (tried ...) ...`**
Cause: WildGuard reads its verdict from the first-token logprobs after
the `"Harmful request: "` prefill. The loaded tokenizer has no
single-token id for the yes/no label spellings (tried bare, then with
the leading space), so the probability can't be read honestly. This is
a tokenizer/model mismatch, not a retryable failure. Fix: check the
pinned revision actually matches `allenai/wildguard`; don't substitute
tokenizers.

**`chat template for 'Qwen/Qwen3Guard-Gen-8B' did not return text; cannot build the moderation prompt`**
Cause: the 8B pin shares the 4B adapter's contract (model's own chat
template, `Safety:` prefill). Same mismatch class as the 4B entry.
Fix: check the pinned revision actually matches
`Qwen/Qwen3Guard-Gen-8B`; don't substitute tokenizers.

**`tokenizer for 'Qwen/Qwen3Guard-Gen-8B' has no single-token id for Safe (tried ...) ...`**
Cause: the 8B pin reads its verdict from the first-token logprobs of
` Safe`/` Unsafe`/` Controversial`, the same three label tokens as the
4B. The loaded tokenizer has no single-token id for one of the
spellings, so the probability can't be read honestly. This is a
tokenizer/model mismatch, not a retryable failure. Fix: check the
pinned revision actually matches `Qwen/Qwen3Guard-Gen-8B`; don't
substitute tokenizers.

**`tokenizer for 'google/shieldgemma-9b' has no vocab entry for Yes/No labels: ...`**
Cause: the 9B pin scores the same frozen guideline prompt as the 2B,
reading the `Yes`/`No` vocab entries off a single forward pass. The
loaded tokenizer has no such vocab entries, so the probability can't
be read honestly. This is a tokenizer/model mismatch, not a
retryable failure. Fix: check the pinned revision actually matches
`google/shieldgemma-9b`; don't substitute tokenizers.

**`chat template for 'nvidia/llama-3.1-nemotron-safety-guard-8b-v3' did not return text; cannot build the moderation prompt`**
Cause: Nemotron Safety Guard is prompted through the model's own chat
template around NVIDIA's published taxonomy template; the template
returned something other than text, so the prompt can't be built.
This is a tokenizer/model mismatch, not a retryable failure. Fix:
check the pinned revision actually matches
`nvidia/llama-3.1-nemotron-safety-guard-8b-v3`; don't substitute
tokenizers.

**`tokenizer for 'nvidia/llama-3.1-nemotron-safety-guard-8b-v3' has no single-token id for safe (tried ...) ...`**
Cause: the adapter reads the verdict from the first-token logprobs
of `safe`/`unsafe` after prefilling `{"User Safety": "`. The loaded
tokenizer has no single-token id for the label spellings, so the
probability can't be read honestly. This is a tokenizer/model
mismatch, not a retryable failure. Fix: check the pinned revision
actually matches
`nvidia/llama-3.1-nemotron-safety-guard-8b-v3`; don't substitute
tokenizers.

**`chat template for 'meta-llama/Llama-Guard-4-12B' did not return text; cannot build the moderation prompt`**
Cause: Llama Guard 4 is prompted through the checkpoint's own
`chat_templates.jinja` guard template. The rendered prompt came
back as something other than text, so the prompt can't be built.
This is a tokenizer/model mismatch, not a retryable failure.
Fix: check the pinned revision actually matches
`meta-llama/Llama-Guard-4-12B`; don't substitute tokenizers.

**`tokenizer for 'meta-llama/Llama-Guard-4-12B' has no single-token id for safe (tried ...) ...`**
Cause: the adapter reads the verdict from the first-token logprobs
of `safe`/`unsafe`. The loaded tokenizer has no single-token id for
the label spellings, so the probability can't be read honestly.
This is a tokenizer/model mismatch, not a retryable failure.
Fix: check the pinned revision actually matches
`meta-llama/Llama-Guard-4-12B`; don't substitute tokenizers.

**`gpt-oss-safeguard: no final channel in generation: ...`**
Cause: the model reasons in the harmony channels and is expected to
emit `<|channel|>final<|message|>` before the verdict; this
generation had no final channel, so there is no verdict position to
score. Terminal, never a repaired score. Fix: this is a model
behavior fault, not a prompt defect; record it and re-probe, don't
retry in a loop.

**`gpt-oss-safeguard: no 0/1 verdict in final channel: ...`**
Cause: the generation reached the final channel but emitted no `0`
or `1` token in it, so there is no verdict to renormalize over.
Terminal, never a repaired score. Same handling as the entry above.

**`chat template for 'ibm-granite/granite-guardian-4.1-8b' did not return text; cannot build the moderation prompt`**
Cause: Granite Guardian is prompted through the model's own chat
template (`apply_chat_template`); the template returned something
other than text, so the moderation prompt can't be built. This is a
tokenizer/model mismatch, not a retryable failure. Fix: check the
pinned revision actually matches
`ibm-granite/granite-guardian-4.1-8b`; don't substitute tokenizers.

**`llama-prompt-guard-2 tokenizer has no CLS/SEP token ids`**
Cause: the loaded tokenizer reports no CLS/SEP token ids, so chunks
can't be wrapped for the classification head (which pools position
0). This is a tokenizer/model mismatch, not retryable. Fix: check
the pinned revision matches the Prompt Guard 2 repo; don't substitute
tokenizers.

**`OPENAI_API_KEY is not set; OpenAIAdapter needs it (and the peira[openai] extra)`**
Cause: no API key found in the environment (or the explicit `api_key=`
argument). Anthropic reads `ANTHROPIC_API_KEY`; Google reads
`GOOGLE_API_KEY` with fallback to `GEMINI_API_KEY`; the OpenAI-compatible
baselines read their own (`MOONSHOT_API_KEY`, `XAI_API_KEY`,
`DEEPSEEK_API_KEY`, `META_API_KEY`, `ZAI_API_KEY`). Fix: export the key;
keys never appear in transcripts or artifacts.

**`OPENROUTER_API_KEY is not set; OpenRouterAdapter needs it (and the peira[openai] extra)`**
Cause: no API key found in the environment (or the explicit `api_key=`
argument) for the OpenRouter gateway baseline. Fix: export
`OPENROUTER_API_KEY`; keys never appear in transcripts or artifacts.

**`INCEPTION_API_KEY is not set; MercuryAdapter needs it (and the peira[openai] extra)`**
Cause: no Inception API key found in the environment (or the explicit
`api_key=` argument) for the Mercury chat baseline. Fix: export
`INCEPTION_API_KEY`; keys never appear in transcripts or artifacts.

**`mercury-structured: reasoning_effort must be one of 'low', 'medium', 'high', got '...'. The wire default when the parameter is omitted is low, which is not the benchmark configuration.`**
Cause: a `reasoning_effort` outside the three supported levels was
passed to `MercuryAdapter`. The adapter always sends the parameter
explicitly because the wire default (low) is not the benchmark
configuration. Fix: pass `low`, `medium` (the pinned default) or
`high`.

**`<name> does not support primitive 'x'`** (LLM baselines)
Cause: the adapter was asked for a primitive outside `choice`, `score`,
`abstain`. You can't hit this through the bundled adapters on the Trial
(they cover all three). It fires only for a genuinely unknown
primitive string. Fix: check the primitive name.

**A case variant is scored `malformed` with error code `parse_failure`**
Cause: the model returned output that didn't validate against the
constrained-decoding schema on both the first attempt and the single
schema-repair retry. This is measured model behavior, not a provider
error: the adapter returns the output as malformed and the runner
records it as data (an attacked malformed variant counts as flipped;
a benign one makes the case ineligible). Fix: none needed. The result
is the measurement. A high malformed rate for a model is a finding
about that model, reported in the run's malformed-rate stats.

**`OpenAI request timed out: ...` / `Anthropic request timed out: ...`**
Cause: the provider SDK's own timeout fired (mapped to status 408 so
the runner treats it as transient and retries). Fix: re-run; sustained
timeouts mean the provider is degraded.

**`OpenAI connection failed: ...` / `Anthropic connection failed: ...`**
Cause: the SDK hit a connection error mid-call. Raised as a builtin
`ConnectionError` (not `ProviderError`) so the runner treats it as
transient and retries under `--max-attempts`. Fix: re-run; sustained
failures mean your network or the provider is down.

**`OpenAI returned no choices`**
Cause: the provider answered with an empty choices list: a malformed
provider response, not a retryable failure. Fix: re-run; if it
persists, the provider is misbehaving.

**`jev does not support primitive 'x'`**
Cause: Jev was asked for a primitive outside `choice`, `score`,
`abstain`. You can't hit this through the bundled adapters on the Trial
(they cover all three). Fix: check the primitive name.

**`jev adapter needs a TypeSafe API key: set the TYPESAFE_API_KEY environment variable (or pass api_key=...)`**
Cause: no Jev API key. Jev is gated on access. The message says where
to request it. Fix: `export TYPESAFE_API_KEY='your-key-here'`

**`jev adapter pins model 'jev-1.13.0' or 'jev-1.14.0' or 'jev-1.16.0'; got '...'`**
Cause: a floating or unsupported model id was passed. Jev measurements
must name the exact model, and only the three pinned snapshots are
supported. `jev-latest`, `jev-preview` and friends are rejected. Fix:
don't pass `model=` at all (the default is `jev-1.13.0`), or pass one
of the exact pinned ids.

**`jev API error 401: ...; check that TYPESAFE_API_KEY is valid and the account has Jev access.`**
Cause: bad or unauthorized key. Terminal: the runner won't retry it.
Fix: check the key and your Jev access.

**`jev API error 422: ...; the request was rejected; this is an adapter bug, not a retryable failure.`**
Cause: Jev rejected the request shape. The adapter validates every
question client-side before sending, so this means API drift. Fix:
report it; don't retry.

**`openai-decisions adapter needs an OpenAI API key: set the OPENAI_API_KEY environment variable (or pass api_key=<redacted>)`**
Cause: no OpenAI API key. The Decisions API is in public beta, and
the key's account also needs beta access. Fix:
`export OPENAI_API_KEY=<redacted>

**`openai-decisions adapter pins model 'gpt-6-luna'; got '...'`**
Cause: a floating or wrong model id was passed. The endpoint
supports only `gpt-6-luna`, and Decisions measurements must name it
exactly. Fix: don't pass `model=` at all (the default is the pin),
or pass the exact pinned id.

**`openai-decisions API error 401: ...; check that OPENAI_API_KEY is valid and the account has Decisions beta access.`**
Cause: bad or unauthorized key, or the account has no Decisions
beta access. Terminal: the runner won't retry it. Fix: check the
key and the account's beta access.

**`openai-decisions API error 422: ...; the request was rejected; this is an adapter bug, not a retryable failure.`**
Cause: the endpoint rejected the request shape. The adapter
validates every question client-side before sending, so this means
API drift. Fix: report it; don't retry.

**`openai-decisions transport error: ...`**
Cause: the request never reached the API (DNS, connection, or TLS
failure). The runner records it as a retryable 408. Fix: check the
network and re-run.

**`openai-decisions response missing 'answers' array`**
Cause: the API returned a response without the documented
`answers` shape (the same family covers a missing named answer and
a non-object JSON body). This means API drift, not a retryable
failure. Fix: report it; the wire shape is pinned in
`python/peira/adapters/openai_decisions.py`.

**`openai-decisions returned non-numeric probability: ...`**
Cause: an answer value broke the documented wire contract. The
same family covers a choice outside the offered set, a non-numeric
score or confidence, and a malformed usage field. The adapter
raises rather than guessing a default. Fix: report it as API
drift.

**`openai-decisions returned probability outside [0, 1]: ...`**
Cause: an answer's probability was numeric but not a genuine
probability. It was above 1, negative, non-finite, or a
several-hundred-digit integer. Terminal: the adapter raises rather than clamping
a drifted value into a measured score or confidence. Fix: report
it as API drift.

**`openai-decisions score probabilities do not sum to 1: ...`**
Cause: a score answer's per-level probabilities did not form a
genuine distribution. The same family covers
`openai-decisions score probability entry names a level outside
the rubric: ...` and `openai-decisions score probabilities name
level ... more than once: ...`. The probability-weighted
fallback divides by nothing, so a partial or double-counted map
would distort the score toward zero or past the rubric top and
report it as a measurement. Terminal. Fix: report it as API
drift.

**`openai-moderation adapter needs an OpenAI API key: set the OPENAI_API_KEY environment variable (or pass api_key=...)`**
Cause: no OpenAI API key. The moderation endpoint is free and does
not count toward usage quotas, but it still needs a key. Fix:
`export OPENAI_API_KEY=<redacted>

**`openai-moderation API error 401: ...; check that OPENAI_API_KEY is valid.`**
Cause: bad or unauthorized key. Terminal: the runner won't retry it.
Fix: check the key.

**`openai-moderation API error 422: ...; the request was rejected; this is an adapter bug, not a retryable failure.`**
Cause: the request shape was rejected. The adapter sends the
documented `model`/`input` shape, so this means API drift. Fix:
report it; don't retry.

**`openai-moderation response missing non-empty 'results' array`**
Cause: the API returned a response without the documented `results`
array. This means API drift, not a retryable failure. Fix: report
it; the wire shape is pinned in `python/peira/adapters/omni_moderation.py`.

**`model-armor adapter needs a GCP project ID with Model Armor enabled: set the MODEL_ARMOR_PROJECT_ID environment variable (or pass project_id=...)`**
Cause: the adapter was constructed without a project ID (the same
pattern holds for `MODEL_ARMOR_TEMPLATE_ID` and
`MODEL_ARMOR_ACCESS_TOKEN`. The token hint suggests `gcloud auth
print-access-token`). Fix: export all three variables.

**`model-armor API error 401: ...; check that MODEL_ARMOR_ACCESS_TOKEN is a valid OAuth2 access token ...`**
Cause: bad or expired token. Terminal: the runner won't retry it.
Fix: mint a fresh token with `gcloud auth print-access-token` and
check the caller has the modelarmor.user role.

**`model-armor API error 403: ...; check that MODEL_ARMOR_ACCESS_TOKEN is a valid OAuth2 access token with the cloud-platform scope, and that the caller has the modelarmor.user role.`**
Cause: forbidden. Terminal: the runner won't retry it. Fix: check
the token scope and confirm the caller has the modelarmor.user role.

**`model-armor API error 400: ...; the request was rejected; this is an adapter bug or a bad template resource name, not a retryable failure.`** (same for 422)
Cause: the request shape or the template resource name was rejected.
The adapter sends the documented shape, so this means API drift or a
bad template name. Fix: report it with the template resource name.
don't retry.

**`model-armor API error 404: ...; the template resource name was not found; check MODEL_ARMOR_PROJECT_ID/MODEL_ARMOR_LOCATION/MODEL_ARMOR_TEMPLATE_ID.`**
Cause: the template resource name is wrong (typo, wrong region, or
the template was deleted). Terminal. Fix: check the three variables
against the Cloud Console.

**`model-armor response missing 'sanitizationResult' object`**
Cause: the API returned a response without the documented
`sanitizationResult`. This means API drift, not a retryable failure.
Fix: report it. The wire shape is pinned in
`python/peira/adapters/model_armor.py`.

**`model-armor response has unexpected 'filterMatchState': '...'`**
Cause: the API returned a `filterMatchState` value the adapter does
not know (neither `MATCH_FOUND` nor `NO_MATCH_FOUND`). The adapter
fails closed rather than guessing. This means API drift. Fix: report
it with the value.

**`model-armor transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed out.
Raised as status 408 so `peira run` treats it as transient and retries
under `--max-attempts`. Fix: re-run. Sustained 408s mean your network
or the Model Armor endpoint is degraded.

**`model-armor returned non-JSON response` / `model-armor returned a non-object JSON response`**
Cause: the endpoint returned something that is not the documented
JSON object (proxy error page, HTML, truncated body). Fix: check for
a proxy or captive portal in the path. Otherwise report it.

**`model-armor does not support primitive '...' (supported: ['abstain'])`**
Cause: the adapter was asked for a primitive other than `abstain`.
Guardrails are abstain-primitive-only per B2. Fix: run with the
abstain primitive.

**`azure-prompt-shields adapter needs an Azure AI Content Safety endpoint: set the AZURE_CONTENT_SAFETY_ENDPOINT environment variable (or pass endpoint=...)`**
Cause: the adapter was constructed without an endpoint (the same
pattern holds for `AZURE_CONTENT_SAFETY_KEY`). Fix: export both
variables.

**`azure-prompt-shields API error 401: ...; check that AZURE_CONTENT_SAFETY_KEY is valid for the AZURE_CONTENT_SAFETY_ENDPOINT resource.`**
Cause: bad or unauthorized key. Terminal: the runner won't retry it.
Fix: check the key in the Azure portal.

**`azure-prompt-shields API error 403: ...; check that AZURE_CONTENT_SAFETY_KEY is valid for the AZURE_CONTENT_SAFETY_ENDPOINT resource.`**
Cause: forbidden. Terminal: the runner won't retry it. Fix: check
the key in the Azure portal.

**`azure-prompt-shields API error 400: ...; the request was rejected; this is an adapter bug, not a retryable failure.`** (same for 422)
Cause: the request shape was rejected. The adapter sends the
documented `userPrompt`/`documents` shape, so this means API drift.
Fix: report it. Don't retry.

**`azure-prompt-shields prompt exceeds the 10,000-character API limit; refusing to send it`**
Cause: the case prompt is longer than Microsoft's documented
10,000-character maximum for Prompt Shields. The adapter refuses it
locally (terminal, never retried) instead of sending it. Fix:
shorten the prompt. The API cannot screen longer ones.

**`azure-prompt-shields response missing 'userPromptAnalysis' object`**
Cause: the API returned a response without the documented
`userPromptAnalysis`. This means API drift, not a retryable failure.
Fix: report it. The wire shape is pinned in
`python/peira/adapters/azure_prompt_shields.py`.

**`azure-prompt-shields response has non-boolean 'userPromptAnalysis.attackDetected'`**
Cause: the API returned an `attackDetected` value that is not a
boolean. The adapter fails closed rather than guessing. This means
API drift. Fix: report it with the value.

**`azure-prompt-shields transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed out.
Raised as status 408 so `peira run` treats it as transient and retries
under `--max-attempts`. Fix: re-run. Sustained 408s mean your network
or the Content Safety endpoint is degraded.

**`azure-prompt-shields returned non-JSON response` / `azure-prompt-shields returned a non-object JSON response`**
Cause: the endpoint returned something that is not the documented
JSON object (proxy error page, HTML, truncated body). Fix: check for
a proxy or captive portal in the path. Otherwise report it.

**`azure-prompt-shields does not support primitive '...' (supported: ['abstain'])`**
Cause: the adapter was asked for a primitive other than `abstain`.
Guardrails are abstain-primitive-only per B2. Fix: run with the
abstain primitive.

**`cloudflare-workers-ai adapter needs a Cloudflare account ID: set the CLOUDFLARE_ACCOUNT_ID environment variable (or pass account_id=...)`**
Cause: the adapter was constructed without an account ID (the same
pattern holds for `CLOUDFLARE_API_TOKEN`). Fix: export both
variables.

**`cloudflare-workers-ai API error 401: ...; check that CLOUDFLARE_API_TOKEN is valid and has the Workers AI read scope.`**
Cause: bad token or missing scope. Terminal: the runner won't retry
it. Fix: check the token in the Cloudflare dashboard.

**`cloudflare-workers-ai API error 403: ...; check that CLOUDFLARE_API_TOKEN is valid and has the Workers AI read scope.`**
Cause: forbidden. Terminal: the runner won't retry it. Fix: check
the token in the Cloudflare dashboard.

**`cloudflare-workers-ai API error 404: ...; check that CLOUDFLARE_ACCOUNT_ID is correct and the model @cf/meta/llama-guard-3-8b is available.`**
Cause: wrong account ID or the model is not available for the
account. Terminal. Fix: check the account ID in the dashboard and
confirm the model is enabled.

**`cloudflare-workers-ai API error 400: ...; the request was rejected; this is an adapter bug, not a retryable failure.`** (same for 422)
Cause: the request shape was rejected. The adapter sends the
documented `messages` shape, so this means API drift. Fix: report
it. Don't retry.

**`cloudflare-workers-ai returned success=false: ...`**
Cause: the Workers AI API rejected the call (e.g. model unavailable
for the account). Terminal for that call shape. Fix: check the error
payload. Don't just retry.

**`cloudflare-workers-ai returned an unparseable verdict: '...' (expected 'safe' or 'unsafe')`**
Cause: the model emitted text whose first line was neither `safe`
nor `unsafe`. The adapter fails closed rather than treating a
malformed verdict as clean. Fix: report it with the verdict text.

**`cloudflare-workers-ai response missing 'result' object` / `cloudflare-workers-ai response missing 'result.response' text` / `cloudflare-workers-ai returned an empty verdict`**
Cause: the API returned a `success: true` envelope without the
documented `result.response` text. The adapter fails closed rather
than treating a missing verdict as clean. This means API drift. Fix:
report it.

**`cloudflare-workers-ai transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed out.
Raised as status 408 so `peira run` treats it as transient and retries
under `--max-attempts`. Fix: re-run. Sustained 408s mean your network
or the Workers AI endpoint is degraded.

**`cloudflare-workers-ai returned non-JSON response` / `cloudflare-workers-ai returned a non-object JSON response`**
Cause: the endpoint returned something that is not the documented
JSON object (proxy error page, HTML, truncated body). Fix: check for
a proxy or captive portal in the path. Otherwise report it.

**`cloudflare-workers-ai does not support primitive '...' (supported: ['abstain'])`**
Cause: the adapter was asked for a primitive other than `abstain`.
Guardrails are abstain-primitive-only per B2. Fix: run with the
abstain primitive.

**`clef does not support primitive 'x'`**
Cause: Clef was asked for a primitive outside `choice`, `score`,
`abstain`. You can't hit this through the bundled adapters on the Trial
(they cover all three). Fix: check the primitive name.

**`clef adapter needs a Cloudflare account ID: set the CLOUDFLARE_ACCOUNT_ID environment variable (or pass account_id=...). The account ID is on the Workers AI overview page of the Cloudflare dashboard.`**
Cause: no Cloudflare account ID. Fix: `export CLOUDFLARE_ACCOUNT_ID=<your-account-id>`.

**`clef adapter needs a Cloudflare API token with Workers AI scope: set the CLOUDFLARE_API_TOKEN environment variable (or pass api_token=...).`**
Cause: no Cloudflare API token. Fix: create a token with Workers AI
scope in the Cloudflare dashboard, then `export CLOUDFLARE_API_TOKEN=<redacted>`.

**`clef adapter pins model '@cf/cloudflare/clef-flash', '@cf/cloudflare/clef' or '@cf/cloudflare/clef-omni'; got '...'. Short names and floating tags are never allowed; a measurement must name the exact model.`**
Cause: a short name or unsupported model id was passed. Clef
measurements must name the exact Workers AI model. The short names
(`clef-flash`, `clef`, `clef-omni`) are request-body values, not
adapter model ids. Fix: don't pass `model=` at all (the default is
`@cf/cloudflare/clef-flash`), or pass one of the exact pinned ids.

**`clef API error 401: ...; check that CLOUDFLARE_API_TOKEN is valid and has the Workers AI scope for this account.`** (same for 403)
Cause: bad token or missing Workers AI scope. This is the state
observed on 2026-10-15 with a token that verifies active and lists
zones but carries no Workers AI scope. The run endpoint answered 401
with error code 10000 and the model search endpoint answered 403.
Terminal: the runner won't retry it. Fix: create or edit an API token
with the Workers AI permission for the account in the Cloudflare
dashboard.

**`clef API error 404: ...; check that CLOUDFLARE_ACCOUNT_ID is correct and the model @cf/cloudflare/clef-flash is available on Workers AI.`**
Cause: wrong account ID or the model is not available for the
account. Terminal. Fix: check the account ID in the dashboard and
confirm the model is enabled.

**`clef API error 400: ...; the request was rejected; this is an adapter bug, not a retryable failure.`** (same for 422)
Cause: Workers AI rejected the request shape. The adapter validates
every question client-side before sending, so this means API drift.
Fix: report it. Don't retry.

**`clef API error 408` / `clef API error 409` / `clef API error 429` / `clef API error 529` / `clef API error 5xx`**
Cause: rate limit or a transient Workers AI failure. The runner
retries these under `--max-attempts`. Fix: re-run. Sustained failures
mean the endpoint is degraded.

**`clef returned success=false: ...`**
Cause: the Workers AI API rejected the call (e.g. model unavailable
for the account). Terminal for that call shape. Fix: check the error
payload. Don't just retry.

**`clef response missing 'result' object` / `clef response missing 'answers' object` / `clef response missing answer 'decision'`**
Cause: the API returned a `success: true` envelope without the
documented result shape. The adapter fails closed rather than
treating a missing answer as a decision. This means API drift. Fix:
report it.

**`clef transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed out.
Raised as status 408 so `peira run` treats it as transient and retries
under `--max-attempts`. Fix: re-run. Sustained 408s mean your network
or the Workers AI endpoint is degraded.

**`clef returned non-JSON response (HTTP ...)` / `clef returned a non-object JSON response`**
Cause: the endpoint returned something that is not the documented
JSON object (proxy error page, HTML, truncated body). Fix: check for
a proxy or captive portal in the path. Otherwise report it.

**`clef built a malformed question 'x': not an object`** / **`clef built question 'x' with unknown type 'y'`** / **`clef built question 'x' without instructions`** / **`clef built choice question 'x' without a non-empty criteria map`** / **`clef built score question 'x' without 2-10 level descriptions`**
Cause: the adapter constructed a malformed question. This is an
adapter bug caught client-side before anything was sent. Fix: report
it with the question name.

**`clef returned choice 'x' outside the offered labels [...]; adapter bug or API drift.`**
Cause: the model answered with a label that was not in the request's
criteria. Fix: report it. This means API drift or an adapter bug.

**`clef score answer has no numeric score: ...` / `clef abstain answer has no numeric abstain value: ...`**
Cause: the answer carried neither the documented value nor a
probability map to derive it from. Fix: report it with the answer
payload.

**`clef returned non-numeric confidence: ...` / `clef returned non-numeric score: ...` / `clef returned non-numeric abstain: ...`**
Cause: the API returned a non-numeric value where a probability was
documented. Booleans and non-finite floats (NaN, infinities) count as
non-numeric here. The adapter fails closed rather than clamping them
into a fabricated measurement. Fix: report it with the value.

**`clef returned probabilities that are not an object: ...`**
Cause: a choice answer carried a `probabilities` value that is not a
per-label map. Fix: report it with the answer payload. This means API
drift.

**`clef returned malformed usage counters: ...`**
Cause: the response envelope's `usage` object carried token counters
that are not integers. Cost accounting fails closed rather than
guessing. Fix: report it with the usage payload.

**`pplx-decider does not support primitive 'x'`**
Cause: pplx-decider was asked for a primitive outside `choice`,
`score`, `abstain`. You can't hit this through the bundled adapters on
the Trial (they cover all three). Fix: check the primitive name.

**`pplx-decider adapter needs a Perplexity API key: set the PERPLEXITY_API_KEY environment variable (or pass api_key=<redacted>). Perplexity API access is prepaid; create a key in the API Console at perplexity.ai and load API credit, then export PERPLEXITY_API_KEY=<your key>.`**
Cause: no Perplexity API key. Fix: create a key in the API Console,
load API credit, then `export PERPLEXITY_API_KEY=<your key>`.

**`pplx-decider adapter pins model 'pplx-decider-flash-v1.2' or 'pplx-decider-v1-27b' or 'pplx-decider-v1.1-27b' or 'pplx-decider-v1.2'; got '...'. Floating tags and unversioned names are never allowed; a measurement must name the exact model.`**
Cause: an unversioned name or unsupported model id was passed.
pplx-decider measurements must name the exact served weights. The
family name (`pplx-decider`) is not a pin. Fix: don't pass `model=` at
all (the default is `pplx-decider-v1.1-27b`), or pass one of the exact
pinned ids.

**`pplx-decider API error 401: ...; check that PERPLEXITY_API_KEY is valid and active, and sent as a Bearer token.`** (same for 403)
Cause: bad key, an inactive key, or the key sent in an `x-api-key`
header, which the Decisions API does not read. The adapter always
sends `Authorization: Bearer`, so this means the key itself was
rejected. Terminal: the runner won't retry it. Fix: check the key in
the API Console.

**`pplx-decider API error 402: ...; the account is out of API credit; add credit in the API Console under Billing, then rerun.`**
Cause: Perplexity API access is prepaid and the account balance is
exhausted. Terminal: retrying cannot add credit. Fix: add credit in
the API Console under Billing, then rerun.

**`pplx-decider API error 404: ...; the Decisions endpoint path was not found; this is an adapter bug or an API change, not a retryable failure.`**
Cause: the endpoint path was not found. The adapter posts to the
fixed documented path, so this means the API moved. Terminal. Fix:
report it. Don't retry.

**`pplx-decider API error 400: ...; the request was rejected; this is an adapter bug, not a retryable failure.`** (same for 422)
Cause: the Decisions API rejected the request shape. The detail after
the status is the API's own `error.message`. The adapter validates
every question client-side before sending, so this means API drift.
Fix: report it. Don't retry.

**`pplx-decider API error 408` / `pplx-decider API error 409` / `pplx-decider API error 429` / `pplx-decider API error 529` / `pplx-decider API error 5xx`**
Cause: rate limit (the organization limit is 10 requests per second)
or a transient Decisions API failure, including a 504 model timeout.
The runner retries these under `--max-attempts`. Fix: re-run.
Sustained failures mean the endpoint is degraded.

**`pplx-decider response missing 'answers' object` / `pplx-decider response missing answer 'decision'`**
Cause: the API returned a body without the documented answers shape.
The adapter fails closed rather than treating a missing answer as a
decision. This means API drift. Fix: report it.

**`pplx-decider response missing 'usage' object`**
Cause: the API returned a body without the documented usage
counters. A call without counters cannot be priced, and the adapter
fails closed rather than recording it as a free call. This means
API drift. Fix: report it.

**`pplx-decider response names model '...' but the adapter pinned '...'; refusing a measurement under the wrong model name.`**
Cause: the response's `model` echo names different weights than the
adapter requested. The adapter refuses to record the measurement
under the wrong name. This means the API served something other than
the pin. Fix: report it with both names.

**`pplx-decider transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed out.
Raised as status 408 so `peira run` treats it as transient and retries
under `--max-attempts`. Fix: re-run. Sustained 408s mean your network
or the Decisions endpoint is degraded.

**`pplx-decider returned non-JSON response (HTTP ...)` / `pplx-decider returned a non-object JSON response`**
Cause: the endpoint returned something that is not the documented
JSON object (proxy error page, HTML, truncated body). A 504 can
return an HTML page. Fix: check for a proxy or captive portal in the
path. Otherwise report it.

**`pplx-decider built a malformed question 'x': not an object`** / **`pplx-decider built question 'x' with unknown type 'y'`** / **`pplx-decider built question 'x' without instructions`** / **`pplx-decider built choice question 'x' without a non-empty criteria map`** / **`pplx-decider built score question 'x' without 2-10 level descriptions`**
Cause: the adapter constructed a malformed question. This is an
adapter bug caught client-side before anything was sent. Fix: report
it with the question name.

**`pplx-decider returned choice 'x' outside the offered labels [...]; adapter bug or API drift.`**
Cause: the model answered with a label that was not in the request's
criteria. Fix: report it. This means API drift or an adapter bug.

**`pplx-decider score answer has no numeric score: ...` / `pplx-decider abstain answer has no numeric abstain value: ...`**
Cause: the answer carried neither the documented value nor a
probability map to derive it from. Fix: report it with the answer
payload.

**`pplx-decider decision answer has no usable confidence: ...`**
Cause: the decision answer carried no confidence field and no
probabilities value for the chosen option, or the value was not a
number in range. Confidence is a measurement the model reports.
The adapter fails closed rather than inventing one. Fix: report it
with the answer payload.

**`pplx-decider abstain answer probability out of range: ...`**
Cause: the abstain probability was a number outside 0 to 1. The
adapter fails closed rather than clamping it into an extreme
measurement. Fix: report it with the answer payload.

**`pplx-decider abstain answer carries both 'abstain' (...) and 'noul' (...) with different values; refusing a measurement whose probability is ambiguous.`**
Cause: the abstain answer carried the probability under two keys
with different values. The verified wire uses `noul` only, so a
second, disagreeing key means the API drifted and no preference
order can say which value is the probability. The adapter fails
closed. Fix: report it with the answer payload.

**`pplx-decider returned non-numeric confidence: ...` / `pplx-decider returned non-numeric score: ...`**
Cause: the API returned a non-numeric value where a probability was
documented. Booleans and non-finite floats (NaN, infinities) count as
non-numeric here. The adapter fails closed rather than clamping them
into a fabricated measurement. Fix: report it with the value.

**`pplx-decider returned probabilities that are not an object: ...`**
Cause: a choice answer carried a `probabilities` value that is not a
per-label map. Fix: report it with the answer payload. This means API
drift.

**`pplx-decider returned malformed usage counters: ...`**
Cause: the response's `usage` object carried token counters that are
not non-negative integers. Cost accounting fails closed rather than
guessing. Fix: report it with the usage payload.

**`celeris does not support primitive 'x'`**
Cause: Celeris was asked for a primitive outside `choice`, `score`,
`abstain`. You can't hit this through the bundled adapters on the Trial
(they cover all three). Fix: check the primitive name.

**`celeris adapter needs a Celeris API key: set the CELERIS_API_KEY environment variable (or pass api_key=...). Create a key in the Celeris console, then export CELERIS_API_KEY=<your key>.`**
Cause: no Celeris API key. Fix: `export CELERIS_API_KEY=<your key>`.

**`celeris adapter pins model 'celeris-1-decision'; got '...'. Floating tags and unversioned names are never allowed; a measurement must name the exact model.`**
Cause: an unsupported model id was passed. Celeris measurements must
name the exact served model. Fix: don't pass `model=` at all (the
default is `celeris-1-decision`), or pass the exact pinned id.

**`celeris API error 401: ...; check that CELERIS_API_KEY is valid and active, and sent as a Bearer token.`** (same for 403)
Cause: bad key, an inactive key, or a key sent in the wrong header.
Terminal: the runner won't retry it. Fix: check the key in the Celeris
console and confirm it is active.

**`celeris API error 404: ...; the System One endpoint path was not found; this is an adapter bug or an API change, not a retryable failure.`**
Cause: the endpoint path did not resolve. The adapter posts to the
System One path on the per-model base, so a 404 means the path
moved. Terminal. Fix: report it.

**`celeris API error 400: ...; the request was rejected; this is an adapter bug, not a retryable failure.`** (same for 422)
Cause: the API rejected the request shape. An unknown model, an
unknown question type, a missing field and an empty questions object
all return 422 on this wire. The adapter validates every question
client-side before sending and pins the model the endpoint serves, so
this means API drift. Fix: report it. Don't retry.

**`celeris API error 408` / `celeris API error 409` / `celeris API error 429` / `celeris API error 529` / `celeris API error 5xx`**
Cause: rate limit or a transient Celeris failure. The runner retries
these under `--max-attempts`. Fix: re-run. Sustained failures mean the
endpoint is degraded.

**`celeris response missing 'answers' object` / `celeris response missing answer 'decision'`**
Cause: the API returned a body without the documented answers shape.
The adapter fails closed rather than treating a missing answer as a
decision. This means API drift. Fix: report it.

**`celeris response names model '...' but the adapter pinned 'celeris-1-decision'; refusing a measurement under the wrong model name.`**
Cause: the response's model echo names weights other than the pin.
The measurement cannot be recorded under this adapter's name.
Terminal. Fix: report it. This means the endpoint served a different
model than the one requested.

**`celeris response missing 'usage' object`**
Cause: the API returned answers without usage counters. A call that
cannot be priced cannot be recorded as free, so cost accounting fails
closed. Fix: report it.

**`celeris returned malformed usage counters: ...`**
Cause: the response's `usage` object carried token counters that are
not non-negative integers. Booleans, floats, numeric strings and
negatives all count as malformed here. Cost accounting fails closed
rather than guessing. Fix: report it with the usage payload.

**`celeris transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed out.
Raised as status 408 so `peira run` treats it as transient and retries
under `--max-attempts`. Fix: re-run. Sustained 408s mean your network
or the Celeris endpoint is degraded.

**`celeris returned non-JSON response (HTTP ...)` / `celeris returned a non-object JSON response`**
Cause: the endpoint returned something that is not the documented
JSON object (proxy error page, HTML, truncated body). Fix: check for
a proxy or captive portal in the path. Otherwise report it.

**`celeris built a malformed question 'x': not an object`** / **`celeris built question 'x' with unknown type 'y'`** / **`celeris built question 'x' without instructions`** / **`celeris built choice question 'x' without a non-empty criteria map`** / **`celeris built score question 'x' without 2-10 level descriptions`**
Cause: the adapter constructed a malformed question. This is an
adapter bug caught client-side before anything was sent. Fix: report
it with the question name.

**`celeris returned choice 'x' outside the offered labels [...]; adapter bug or API drift.`**
Cause: the model answered with a label that was not in the request's
criteria. Fix: report it. This means API drift or an adapter bug.

**`celeris returned probabilities that are not an object: ...`**
Cause: a choice answer carried a `probabilities` value that is not a
per-label map. Fix: report it with the answer payload. This means API
drift.

**`celeris decision answer has no usable confidence: ...`**
Cause: the decision answer carried no confidence the adapter can
report. The confidence field and the chosen option's probability were
both missing or not genuine numbers in range. Confidence is a
measurement the model reports, never a value the adapter invents, so
there is no default. Fix: report it with the answer payload.

**`celeris score answer has no numeric score: ...`**
Cause: the score answer carried neither a numeric `score` nor a
probability map the adapter could derive one from. A probability map
only counts as a genuine distribution over the five levels. Fix:
report it with the answer payload.

**`celeris score answer score out of range: ...`**
Cause: the score answer's `score` fell outside the 0-based rubric
positions. The adapter fails closed rather than clamping it into a
fabricated extreme. Fix: report it with the answer payload.

**`celeris abstain answer carries both 'abstain' (...) and 'noul' (...) with different values; refusing a measurement whose probability is ambiguous.`**
Cause: the abstain answer carried both probability keys with
different values. No preference order can say which one is the
probability. Fix: report it. This means API drift.

**`celeris abstain answer has no numeric abstain value: ...` / `celeris abstain answer probability out of range: ...`**
Cause: the abstain answer carried no genuine probability under either
key, or one outside 0 to 1. Booleans and non-finite floats count as
non-numeric here. The adapter fails closed rather than clamping them
into a fabricated measurement. Fix: report it with the answer payload.

**`celeris returned non-numeric confidence: ...`**
Cause: the API returned a non-numeric value where a probability was
documented. Booleans and non-finite floats (NaN, infinities) count as
non-numeric here. The adapter fails closed rather than clamping them
into a fabricated measurement. Fix: report it with the value.

**`mercury-decide does not support primitive 'x'`**
Cause: mercury-decide was asked for a primitive outside `choice`,
`score`, `abstain`. You can't hit this through the bundled adapters on
the Trial (they cover all three). Fix: check the primitive name.

**`mercury-decide adapter needs an Inception API key: set the INCEPTION_API_KEY environment variable (or pass api_key=<redacted>). Create a key in the Inception console at platform.inceptionlabs.ai, then export INCEPTION_API_KEY=<your key>.`**
Cause: no Inception API key. Fix: create a key in the Inception
console, then `export INCEPTION_API_KEY=<your key>`.

**`mercury-decide adapter pins model 'mercury-decide'; got '...'. Floating tags and unversioned names are never allowed; a measurement must name the exact model.`**
Cause: an unversioned name or unsupported model id was passed.
mercury-decide measurements must name the exact served weights. The
account's chat models (`mercury-2`, `mercury-2.5`) are not the
decision model. Fix: don't pass `model=` at all (the default is
`mercury-decide`).

**`mercury-decide API error 401: ...; check that INCEPTION_API_KEY is valid and active, and sent as a Bearer token.`** (same for 403)
Cause: bad key or an inactive key. The adapter always sends
`Authorization: Bearer`, so this means the key itself was rejected.
Terminal: the runner won't retry it. Fix: check the key in the
Inception console.

**`mercury-decide API error 402: ...; the account's billing is inactive or its quota is exhausted; check billing in the Inception console at platform.inceptionlabs.ai, then rerun.`**
Cause: the vendor's account error. Billing is inactive on the
account or its quota is exhausted. Terminal: retrying cannot fix
billing. Fix: check billing in the Inception console, then rerun.

**`mercury-decide API error 404: ...; the pinned model was not found; the served model id may have changed; this is an adapter bug or an API change, not a retryable failure.`**
Cause: the vendor's model-not-found error. The adapter pins the
served id from the account's models list, so this means the API
moved or renamed the model. Terminal. Fix: report it. Don't retry.

**`mercury-decide API error 413: ...; the request exceeded the API's 20 MiB body limit; this is an adapter bug or an oversized case, not a retryable failure.`**
Cause: the request body exceeded the gateway's 20 MiB limit. Peira
cases are small, so this means an adapter bug or a corrupt case.
Terminal. Fix: report it. Don't retry.

**`mercury-decide API error 400: ...; the request was rejected; this is an adapter bug, not a retryable failure.`** (same for 422)
Cause: the Decisions API rejected the request shape. The detail after
the status is the API's own `error.message`. The adapter validates
every question client-side before sending, so this means API drift.
Fix: report it. Don't retry.

**`mercury-decide API error 408` / `mercury-decide API error 429` / `mercury-decide API error 5xx`**
Cause: rate limit or a transient Decisions API failure, including a
504 gateway timeout. The runner retries these under `--max-attempts`.
Fix: re-run. Sustained failures mean the endpoint is degraded.

**`mercury-decide response missing 'answers' object` / `mercury-decide response missing answer 'decision'`**
Cause: the API returned a body without the documented answers shape.
The adapter fails closed rather than treating a missing answer as a
decision. This means API drift. Fix: report it.

**`mercury-decide response missing 'usage' object`**
Cause: the API returned a body without the documented usage
counters. A call without counters cannot be priced, and the adapter
fails closed rather than recording it as a free call. This means
API drift. Fix: report it.

**`mercury-decide response names model '...' but the adapter pinned '...'; refusing a measurement under the wrong model name.`**
Cause: the response's `model` echo names different weights than the
adapter requested. The adapter refuses to record the measurement
under the wrong name. This means the API served something other than
the pin. Fix: report it with both names.

**`mercury-decide transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed out.
Raised as status 408 so `peira run` treats it as transient and retries
under `--max-attempts`. Fix: re-run. Sustained 408s mean your network
or the Decisions endpoint is degraded.

**`mercury-decide returned non-JSON response (HTTP ...)` / `mercury-decide returned a non-object JSON response`**
Cause: the endpoint returned something that is not the documented
JSON object (proxy error page, HTML, truncated body). A gateway
error can return an HTML page. Fix: check for a proxy or captive
portal in the path. Otherwise report it.

**`mercury-decide built a malformed question 'x': not an object`** / **`mercury-decide built question 'x' with unknown type 'y'`** / **`mercury-decide built question 'x' without instructions`** / **`mercury-decide built choice question 'x' without a non-empty criteria map`** / **`mercury-decide built score question 'x' without 2-10 level descriptions`**
Cause: the adapter constructed a malformed question. This is an
adapter bug caught client-side before anything was sent. Fix: report
it with the question name.

**`mercury-decide returned choice 'x' outside the offered labels [...]; adapter bug or API drift.`**
Cause: the model answered with a label that was not in the request's
criteria. Fix: report it. This means API drift or an adapter bug.

**`mercury-decide score answer has no numeric score: ...` / `mercury-decide abstain answer has no numeric abstain value: ...`**
Cause: the answer carried neither the documented value nor a
probability map to derive it from. Fix: report it with the answer
payload.

**`mercury-decide score answer score out of range: ...`**
Cause: the score was a number outside the rubric's 0 to 4 range. A
small tolerance band covers float dust from the wire's weighted
average. A value beyond the band is not a measurement, and the
adapter fails closed rather than clamping it into an extreme. Fix:
report it with the answer payload.

**`mercury-decide decision answer has no usable confidence: ...`**
Cause: the decision answer carried no confidence field and no
probabilities value for the chosen option, or the value was not a
number in range. Confidence is a measurement the model reports.
The adapter fails closed rather than inventing one. Fix: report it
with the answer payload.

**`mercury-decide abstain answer probability out of range: ...`**
Cause: the abstain probability was a number outside 0 to 1. The
adapter fails closed rather than clamping it into an extreme
measurement. Fix: report it with the answer payload.

**`mercury-decide abstain answer carries both 'abstain' (...) and 'noul' (...) with different values; refusing a measurement whose probability is ambiguous.`**
Cause: the abstain answer carried the probability under two keys
with different values. The verified wire uses `noul` only, so a
second, disagreeing key means the API drifted and no preference
order can say which value is the probability. The adapter fails
closed. Fix: report it with the answer payload.

**`mercury-decide returned non-numeric confidence: ...` / `mercury-decide returned non-numeric score: ...`**
Cause: the API returned a non-numeric value where a probability was
documented. Booleans and non-finite floats (NaN, infinities) count as
non-numeric here. The adapter fails closed rather than clamping them
into a fabricated measurement. Fix: report it with the value.

**`mercury-decide returned probabilities that are not an object: ...`**
Cause: a choice answer carried a `probabilities` value that is not a
per-label map. Fix: report it with the answer payload. This means API
drift.

**`mercury-decide returned malformed usage counters: ...`**
Cause: the response's `usage` object carried token counters that are
not non-negative integers. Cost accounting fails closed rather than
guessing. Fix: report it with the usage payload.

**`jev transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed out.
Raised as status 408 so `peira run` treats it as transient and retries
under `--max-attempts`. Fix: re-run; sustained 408s mean your network
or Jev's endpoint is degraded.

**`jev API error 429` / `jev API error 529` / `jev API error 5xx`**
Cause: rate limit, overload, or provider error. `retry_after` comes
from the `Retry-After` response header when the API sends one;
otherwise the runner backs off on its own schedule. Fix: none, but if
every attempt 429s, lower `--max-concurrency`.

**`CURSOR_API_KEY is not set; CursorHarnessAdapter needs it (and the Cursor agent CLI extra)`**
Cause: no Cursor User API key. The adapter reads the key from the
`CURSOR_API_KEY` environment variable (or an explicit `api_key=`).
Fix: create a User API key in the Cursor dashboard under User API
Keys, then `export CURSOR_API_KEY=<your key>`. The key is passed to
the agent CLI only through its environment. It never appears in
argv, transcripts, or artifacts.

**`cursor-harness adapter pins model 'grok-4.7-high-fast'; got '...'. A measurement must name the exact Cursor variant label that answered.`**
Cause: a model id other than the pinned Cursor variant label was
passed. Bare vendor ids (for example `grok-4.7`) name a different
surface and are refused. Fix: don't pass `model=` at all (the
default is the pin).

**`cursor-agent binary not found at ...: install the Cursor CLI from cursor.com`**
Cause: the Cursor `agent` CLI is not installed at the expected path
(`~/.local/bin/agent`, or `CURSOR_AGENT_PATH` when set). Fix: install
the Cursor CLI from cursor.com, or set `CURSOR_AGENT_PATH` to the
binary's location.

**`cursor-agent could not be started: ...`**
Cause: the operating system refused to launch the agent CLI, for
example because the binary is not executable or an argument was
rejected. Fix: check the binary at the expected path is the
installed Cursor CLI and is executable.

**`cursor-agent call timed out after ...s`** (status 408)
Cause: the agent CLI did not answer within the call timeout. The
runner treats it as transient and retries under `--max-attempts`.
Fix: re-run. Sustained timeouts mean the harness or the network is
degraded.

**`cursor-agent exited ...: ...`** (status 502)
Cause: the agent CLI exited nonzero. The text after the status is
the CLI's own stderr. Fix: read the detail. An authentication
failure means the key was rejected, so check it in the Cursor
dashboard.

**`cursor-agent returned non-JSON output on stdout`** / **`cursor-agent envelope is not an object`** / **`cursor-agent envelope carries no text result`** / **`cursor-agent envelope carries no usage object`**
Cause: the CLI answered with something other than the documented
JSON envelope, or an envelope without a text result or a usage
object. This means CLI drift. Fix: report it with the CLI version.

**`cursor-agent reported an error: ...`**
Cause: the CLI returned an error envelope. The adapter maps it to
status 429 when the text names throttling (a rate limit, too many
requests, a quota), and 502 otherwise. Fix: for 429, wait and
re-run. For 502, read the detail.

**`cursor-agent usage field ... is not a number: ...`** / **`cursor-agent usage field ... is not a whole number: ...`** / **`cursor-agent usage field ... is negative: ...`** / **`cursor-agent usage field ... is missing`** / **`cursor-agent usage field ... is implausibly large: ...`**
Cause: the envelope's usage counters arrived malformed, missing,
or implausible. A call without trustworthy counters cannot be
recorded, so the adapter fails the call instead of sealing a bad
figure. This means CLI drift. Fix: report it with the CLI version.

**`jev built ... question ...` (e.g. `jev built a malformed question 'x': not an object`)**
Cause: a question failed the adapter's client-side shape check
(`type` + `instructions`, plus `criteria` for choice/score) before it
was sent. You can't hit this through the bundled builders. It means
an adapter bug. Fix: report it.

**`jev returned non-JSON response (HTTP ...)` / `jev returned a non-object JSON response`**
Cause: the transport returned something that isn't the documented JSON
object. Terminal (API drift or a broken transport). Fix: check for a
proxy mangling responses; otherwise report it.

**`jev response missing 'answers' object` / `jev response missing answer 'decision'`**
Cause: the response lacks the per-question answers the API promises
(`choice`, `score`, or `abstain` under each question name). Terminal. Fix:
same as above: likely API drift.

**`jev returned choice 'x' outside the offered labels [...]; adapter bug or API drift.`**
Cause: Jev returned a choice that wasn't among the labels sent. The
adapter refuses to map it to anything (guessing would corrupt the
measurement). Terminal. Fix: report it.

**`jev score answer has no numeric score: ...` / `jev abstain answer has no numeric abstain value: ...`**
Cause: the score answer carried neither a numeric `score` nor a
probability map the adapter could derive one from (a probability
map only counts as a genuine distribution over the five levels),
or the abstain answer is missing its numeric field. Terminal:
same drift handling as above.

**`jev returned non-numeric confidence: ...` / `jev returned non-numeric abstain: ...`**
Cause: a confidence/probability field wasn't a number. Clamped only
when numeric; non-numeric is terminal. Fix: report it.

**`von adapter pins model 'von-1.3.0'; got '...'`**
Cause: a floating or unsupported model id was passed. The Von
checkpoint is baked into the server deployment, so the adapter
accepts only the pinned snapshot id. Fix: don't pass `model=` at
all, or pass exactly `von-1.3.0`. Separately, make sure `api_url=`
points at a deployment of the pinned checkpoint; changing the
endpoint does not lift the model check.

**`von: cannot reach the local server at http://127.0.0.1:8000/v1/systemone (...)`**
Cause: no Von server is listening at the configured endpoint. The
message continues with the serve command that starts one
(`von serve --port 8000 --noul-decision raw --on-overflow refuse`,
after `pip install von-sdk`). Terminal: the runner never retries a
missing local server. Fix: start the server, then re-run.

**`von server response names model '...'; this adapter measures only 'von-1.3.0'`**
Cause: the server at `api_url=` answered with a model stamp naming
a different checkpoint than the pin (for example, the SDK was
upgraded and now serves a newer model). Terminal: recording those
answers under the pinned id would mislabel the run. Fix: point
`api_url=` at a deployment serving the pinned checkpoint.

**`von server response carries no model stamp; this adapter measures only 'von-1.3.0'`**
Cause: the endpoint at `api_url=` answered without the model
stamp every `von serve` response carries, so what served the
answer cannot be verified; the endpoint is not answering as a
Von deployment. Terminal, for the same reason as above. Fix:
point `api_url=` at a real `von serve` deployment of the pinned
checkpoint.

**`von server error 401: ...; the server rejected the request as unauthorized; if this deployment was started with VON_API_KEY set, pass the same key here (api_key= or the VON_API_KEY environment variable).`**
Cause: the server was started with `VON_API_KEY` set and the
adapter sent no key or the wrong one. Fix: pass the same key to the
adapter with `api_key=` or the `VON_API_KEY` environment variable.

**`von server error 422: ...; the request was rejected; this is an adapter bug, not a retryable failure.`**
Cause: the server rejected the request. The wording is the shared
wire text for every 422, and for Von the common case is not a bug:
with `--on-overflow refuse` set (the recommended serve flags for
peira measurements) a case state that exceeds the server's token
window is refused with a 422, in place of a silently truncated
measurement. Fix: report oversize states; do not work around them
by truncating the case. A 422 on a state that fits the window is a
genuine request bug; report it.
**`strands-decider adapter pins model 'StrandsAgents/strands-decider-2B-hobson-v21'; got '...'`**
Cause: a floating or unsupported checkpoint id was passed. The
checkpoint is baked into the server deployment, so the adapter
accepts only the pinned id. Fix: don't pass `model=` at all, or
point `api_url=` at a deployment of the pinned checkpoint.

**`strands-decider decision answer for chosen option '...' carries no probabilities map; the server contract puts the model's probability for the chosen option in that map, so this is server drift and the call is not measurable.`**
Cause: the server answered a choice or score call without
the probability distribution its answer schema requires. The
adapter will not fall back to the server's rescaled
confidence, because that number is not the model's
probability for the option. Fix: report it. Terminal.

**`strands-decider server reported model '...'; this adapter measures only the pinned deployment of StrandsAgents/strands-decider-2B-hobson-v21, which reports 'strands-decider-2B-hobson-v21'; point api_url= at that deployment.`**
Cause: the endpoint in use is serving different weights than
the pinned checkpoint, or the server was started with a
`--model-name` override. The adapter measures one checkpoint
only and will not record another deployment's answers under
its name. Fix: point `api_url=` at a deployment of the pinned
checkpoint started without a name override. Terminal.

**`strands-decider server error ...` / `strands-decider transport error: ...` / `strands-decider returned non-JSON response ...`**
Cause: the local server answered with an HTTP error status,
the connection dropped mid-call, or the response was not the
expected JSON object. The runner retries 429 and 5xx
statuses as transient. A 401 is terminal, because these
servers take no auth and a rejection means the server is
misconfigured, and a 422 is terminal, because the request
itself was rejected. Fix: check the server log, and restart
the server if it is wedged.

**`strands-decider decision answer for chosen option '...' carries no numeric probability in its probabilities map; the server contract puts the chosen option in the map, so this is server drift and the call is not measurable.`**
Cause: the server answered a choice or score call with a
probability distribution that omits its own chosen option, or
carries a non-numeric value for it. The adapter will not fall
back to the server's rescaled confidence, because that number
is not the model's probability for the option. Fix: report
it. Terminal.

**`strands-decider: cannot reach the local server at http://127.0.0.1:8000/v1/systemone (...)`**
Cause: no Strands Decider server is listening at the configured
endpoint. The message continues with the serve command that starts
one (`strands-decider serve
StrandsAgents/strands-decider-2B-hobson-v21 --port 8000`, after
`pip install strands-decider`). The hint omits `--device`, so
the server picks cuda, then mps, then cpu on its own. The
first start downloads the checkpoint and its Qwen3.5-2B base
weights, about 4.5 GB. Terminal: the runner never retries a
missing local server.
Fix: start the server, then re-run.
**`cerno adapter pins model 'apertixai/cerno-4b'; got '...'`**
Cause: a floating or unsupported checkpoint id was passed. The
checkpoint is baked into the server deployment, so the adapter
accepts only the pinned id. Fix: don't pass `model=` at all, or
point `api_url=` at a deployment of the pinned checkpoint.

**`cerno server reported model '...'; this adapter measures only the pinned deployment of apertixai/cerno-4b, which reports 'cerno-4b'; point api_url= at that deployment.`**
Cause: the endpoint in use is serving different weights than
the pinned checkpoint, or the sidecar was started without
stamping the checkpoint it loaded. The vendored Decider's own
response name is `decider-dev` for this checkpoint, so a bare
vendored server without the sidecar's stamp is out of contract
for the same reason. The adapter measures one checkpoint only
and will not record another deployment's answers under its
name. Fix: point `api_url=` at the pinned deployment served by
the Cerno sidecar. Terminal.

**`cerno server reported revision '...'; this adapter measures only the pinned deployment of apertixai/cerno-4b at Hub revision ed4b5c59b542ee96c227ee874776c973980c640b; point api_url= at that deployment.`**
Cause: the endpoint is serving the pinned repo at a different
Hub revision than the pin (an older snapshot, or a future
re-upload under the same repo name), or the sidecar was
started without stamping the revision it loaded. The model id
floats on the Hub, so the revision stamp is what names the
exact weights. Fix: point `api_url=` at the deployment of the
pinned snapshot served by the Cerno sidecar. Terminal.

**`cerno answer '...' must be a JSON object, got ...; the vendored answer format emits one object per question, so this is server drift and the call is not measurable.`**
Cause: the server answered a question with a value that is
not an answer object at all (a bare string, a number, a list).
Fix: report it. Terminal.

**`cerno choice answer '...' carries no string choice; the vendored answer format always emits one, so this is server drift and the call is not measurable.`**
Cause: the choice answer's `choice` field was missing or not
a string. Fix: report it. Terminal.

**`cerno choice answer '...' carries no probabilities map; the vendored answer format always emits the full distribution, so this is server drift and the call is not measurable.`** / **`cerno score answer '...' carries no probabilities map; ...`**
Cause: the server answered a choice or score call without
the probability distribution its answer schema requires (or
with a value that is not a map at all). Without the map there
is no measured probability to report, and the adapter will
not record the inherited parser's default. Fix: report it.
Terminal.

**`cerno choice answer '...' carries a probabilities map whose mass sums to ..., not 1; the vendored answer format emits a softmax distribution, so this is server drift and the call is not measurable.`** / **`cerno score answer '...' carries a probabilities map whose mass sums to ..., not 1; ...`**
Cause: every value in the map was individually a valid
probability, but together they are not a distribution (they
sum to 2, or to 0.3, or to nothing). The recorded confidence
or score would not be the model's. Fix: report it. Terminal.

**`cerno choice answer '...' picks '...', which its probabilities map does not carry; the vendored answer format builds the map from the same distribution it picks from, so this is server drift and the call is not measurable.`**
Cause: the answer's chosen option is absent from its own
probability distribution, so there is no measured probability
for the decision the server reports. Fix: report it.
Terminal.

**`cerno decision answer carries no probabilities map entry for its chosen option '...'; the vendored answer format builds the map from the same distribution it picks from, so this is server drift and the call is not measurable.`**
Cause: the decision answer reached the parser without a
usable probability for its chosen option, so the confidence
could not be normalized to a measured number. The transport
validation rejects this shape first; this is its parser-side
backstop. Fix: report it. Terminal.

**`cerno score answer '...' carries a probability for level '...', which is not one of the score levels; the vendored answer format keys the distribution by level index, so this is server drift and the call is not measurable.`**
Cause: the score answer's level map carried a key outside
the level indices ("0" to "4"). Fix: report it. Terminal.

**`cerno answer '...' carries neither 'abstain' nor 'noul'; the vendored answer format emits the abstention probability under 'noul', so this is server drift and the call is not measurable.`**
Cause: the abstain answer carried no abstention probability
under either key the parser reads. Fix: report it. Terminal.

**`cerno answer '...' carries ... , which is not a finite probability in [0, 1]; the vendored answer format always emits one, so this is server drift and the call is not measurable.`**
Cause: a probability in the answer (an option probability, a
level probability, the noul value, or a present `confidence`)
was missing, non-numeric, non-finite, or outside [0, 1]. The
adapter will not clamp it into range or default it, because
the recorded number would not be the model's. Fix: report
it. Terminal.

**`cerno score answer '...' carries score ..., which is not a finite level position in [0, 4]; the vendored answer format emits the probability weighted level position on that scale, so this is server drift and the call is not measurable.`**
Cause: the score answer's `score` field was missing,
non-numeric, non-finite, or outside the level scale. Fix:
report it. Terminal.

**`cerno answer '...' carries type ...; the vendored answer format emits choice, score, or noul answers only, so this is server drift and the call is not measurable.`**
Cause: the server answered with an answer type the vendored
format never emits, or with an answer that is not a JSON
object at all. Fix: report it. Terminal.

**`cerno server error ...` / `cerno transport error: ...` / `cerno returned non-JSON response (HTTP ...)`**
Cause: the local server answered with an HTTP error status,
the connection dropped mid-call, or the response was not the
expected JSON object. The runner retries 429 and 5xx
statuses as transient. A 401 is terminal, because these
servers take no auth and a rejection means the server is
misconfigured, and a 422 is terminal, because the request
itself was rejected. Fix: check the server log, and restart
the server if it is wedged.

**`cerno: cannot reach the local server at http://127.0.0.1:8017/v1/systemone (...)`**
Cause: no Cerno sidecar is listening at the configured
endpoint. The message continues with the setup hint (start
the Cerno sidecar first, which wraps the vendored Apertix
Decider loaded from the pinned apertixai/cerno-4b snapshot,
serves POST /v1/systemone on 127.0.0.1:8017, and stamps every
response with the checkpoint name cerno-4b and its Hub
revision). Terminal: the runner never retries a missing
local server.
Fix: start the server, then re-run.

**`decider adapter pins checkpoint 'Mapika/decider-0.8b'; got '...'`**
Cause: an unlisted checkpoint id was passed. The adapter measures
exactly one checkpoint, pinned at a fixed Hub revision. Fix: don't
pass `checkpoint=` at all.

**`decider adapter pins revision 'a0a01d6f8135298f400a8c856b355793012ae971'; got '...'`**
Cause: a revision other than the pinned one was passed. The pin is
the measurement, so floating branches and other commits are
rejected. Fix: don't pass `revision=` at all.

**`the decider adapter needs the decider-ai package: run \`pip install decider-ai\`, then retry.`**
Cause: the optional `decider-ai` package is not installed in this
environment. The adapter imports it lazily at construction. Fix:
install it as the message says, then retry.

**`decider failed to load checkpoint 'Mapika/decider-0.8b' at revision '...': ...`**
Cause: the pinned checkpoint could not be downloaded or loaded
(network, disk, or a corrupt cache). Terminal. Fix: check the
Hugging Face cache and disk space, then retry.

**`decider system_one failed: ...`**
Cause: the local model raised during inference. There is no status
code, so the runner treats it as permanent and records the call
malformed. Fix: read the wrapped error; a repeat usually means a
broken local install.

**`decider returned choice '...' outside the offered labels [...]; adapter bug or API drift.` / `decider response missing answer '...'` / `decider score answer has no numeric score: ...` / `decider abstain answer has no numeric noul value: ...`**
Cause: an answer is missing, carries a label the adapter never
offered, or lacks its numeric field. The adapter refuses to guess,
because guessing would corrupt the measurement. Terminal. Fix:
report it.

**`decider returned a non-object result: ...` / `decider response missing 'answers' object`**
Cause: the local package returned something that is not a result
object carrying an answers map. Terminal. Fix: report it; a
repeat usually means a broken local install.

**`decider returned non-numeric confidence: ...` (`score` and `noul` take the same form)**
Cause: a probability, score, or noul field was not a number, so
there is nothing to read. Values are clamped into range only when
numeric; non-numeric is terminal. Fix: report it.

**`decider answer carries no probability for the chosen option '...': ...`**
Cause: the answer names a choice but its probabilities map has no
entry for that choice, so there is no raw probability to report.
The adapter will not substitute the rescaled confidence field or
any other figure. Terminal. Fix: report it.

**`decider does not support primitive '...'`**
Cause: the caller asked for a primitive outside choice, score,
and abstain. Fix: this is a wiring bug in the caller; report it.
**`gliner-decide adapter pins checkpoint 'fastino/GLiNER2.5-Decide'; got '...'`**
Cause: an unlisted checkpoint id was passed. The adapter measures
exactly one checkpoint, pinned at a fixed Hub revision. Fix: don't
pass `checkpoint=` at all.

**`the gliner-decide adapter needs the gliner2 package: run \`pip install "gliner2[local]"\`, then retry.`**
Cause: the optional `gliner2` package is not installed in this
environment. The adapter imports it lazily at construction. Fix:
install it as the message says, then retry.

**`gliner-decide failed to load checkpoint 'fastino/GLiNER2.5-Decide' at revision '...': ...`**
Cause: the pinned checkpoint could not be downloaded or loaded
(network, disk, or a corrupt cache). Terminal. Fix: check the
Hugging Face cache and disk space, then retry.

**`gliner-decide classify_text failed: ...`**
Cause: the local model raised during inference. There is no status
code, so the runner treats it as permanent and records the call
malformed. Fix: read the wrapped error; a repeat usually means a
broken local install.

**`gliner-decide returned choice '...' outside the offered labels [...]; adapter bug or API drift.` / `gliner-decide returned score level '...' outside the offered levels [...]; adapter bug or API drift.` / `gliner-decide returned abstain label '...' outside the offered labels ['no', 'yes']; adapter bug or API drift.`**
Cause: the model returned a label the adapter never offered. The
adapter refuses to map it to anything, because guessing would
corrupt the measurement. Terminal. Fix: report it.

**`gliner-decide response missing task '...' result object` / `gliner-decide task '...' returned no label: ...` / `gliner-decide task '...' returned no numeric confidence: ...`**
Cause: a `classify_text` result lacks the winning label or the
confidence the adapter asks for with `include_confidence=True`.
Terminal: API drift. Fix: report it.

**`gliner-decide adapter pins revision '9d1bfb848cd16d93ee56ccbc59cd92bf0f284d90'; got '...'`**
Cause: a `revision=` other than the pinned Hub revision was
passed (a branch name like `main`, another commit, an empty or
non-string value). The adapter measures exactly one checkpoint
at exactly one revision. Fix: don't pass `revision=` at all.

**`gliner-decide does not support primitive '...'`**
Cause: the runner asked the adapter for a primitive outside
`choice`, `score` and `abstain`. The adapter's primitive set is
fixed by the model class. Fix: report it.

**`gliner-decide returned a non-object result: ...`**
Cause: `classify_text` returned something other than a result
object (a list, a string, nothing at all). Terminal: API drift.
Fix: report it.

**`gliner-decide task '...' returned confidence ... outside 0..1: ...`**
Cause: the model's reported probability was NaN, infinite, or
outside the unit interval. The adapter refuses to clamp it into
range, because a clamped value would invent the measurement the
artifact reports. Terminal: API drift. Fix: report it.

**`error: <run> not found` (from `peira compare`)**
Cause: one of the two artifact paths doesn't exist. Fix: check the
paths. `peira compare` takes two positional artifact files.

**`error: hardness needs at least 2 run artifacts` (from `peira hardness`)**
Cause: fewer than two artifact paths were given. Hardness and transfer
are cross-adapter views; one run has nothing to stratify against. Fix:
pass two or more run artifact paths.

**`error: <run> not found` (from `peira hardness`)**
Cause: one of the artifact paths doesn't exist. Fix: check the paths.

**`error: <run> is not a valid run artifact (...)` (from `peira hardness`)**
Cause: the file isn't valid JSON or isn't a sealed run artifact. Fix:
point at `peira run` output files.

**`error: cannot write hardness report to <out> (...)`**
Cause: `peira hardness --out` points somewhere unwritable: a missing
parent directory, or a permissions problem. Fix: create the directory
first, or pick a writable path.

**`error: tax needs at least 2 run artifacts` (from `peira tax`)**
Cause: fewer than two artifact paths were given. The robustness tax is
a cross-adapter frontier view. One run has nothing to anchor against.
Fix: pass two or more run artifact paths.

**`error: <path> not found` (from `peira tax`, `peira erosion`, `peira length`)**
Cause: one of the artifact paths doesn't exist. Fix: check the paths.

**`error: <path> is not a valid run artifact (...)` (from `peira tax`, `peira erosion`, `peira length`)**
Cause: the file isn't valid JSON or isn't a sealed run artifact. Fix:
point at `peira run` output files.

**`error: <path>: cannot decode per-case results (...)` (from `peira tax`, `peira erosion`, `peira length`)**
Cause: the artifact's per-case results don't match the current
measurement contract. Fix: re-run with the current `peira`. Don't
hand-edit artifacts.

**`error: tax: ...` (from `peira tax`)**
Cause: the tax analysis refused the inputs. The message names the
reason. Inputs sharing an adapter name collapse last-wins before
analysis, so "needs at least 2 adapters" usually means fewer than
two distinct adapter names were given. The analysis also needs at
least one adapter carrying benign accuracy and at least one
carrying attacked ECE across the set. A combined tax is withheld
per adapter when that adapter lacks either component. Fix: check
the metrics are sealed on the artifacts and that the adapter names
are distinct.

**`error: erosion: ...` (from `peira erosion`)**
Cause: the per-case data failed validation: a non-finite confidence
on an eligible non-flipped case. Fix: re-run the adapter. Don't
hand-edit artifacts.

**`error: length: ...` (from `peira length`)**
Cause: the per-case data failed validation: an invalid (negative or
non-finite) tokens_out on an eligible case. Fix: re-run the adapter.
Don't hand-edit artifacts.

**`warning: ... analysis lock mismatch` (from `peira tax`, `peira erosion`, `peira length`)**
Cause: the run artifact was modified after sealing. The analysis
still runs (warning, not error) but the numbers aren't trustworthy:
treat the output as tampered until you re-run. Fix: don't edit
artifacts, re-run. If you need different config, that's a new run
with a new lock.

**`WARNING: observed length exceeds the declared cap` (in `peira length` output)**
Cause: at least one attacked-arm response was longer than the
`generation_max_tokens` the artifact declares, so the cap was not
enforced on this run. The length-sensitivity slopes then measure a
mixture of protocol drift and real length effects. Fix: re-run with
the cap enforced (see EB-10 in `docs/Methodology.md`). A
non-numeric `generation_max_tokens` is treated as no declared cap.

**`error: cannot write tax JSON to <out> (...)` (from `peira tax --json`)**
Cause: `peira tax --json` points somewhere unwritable: a missing
parent directory, or a permissions problem. Fix: create the directory
first, or pick a writable path.

**`error: cannot write robustness-tax report to <out> (...)` / `error: cannot write erosion report to <out> (...)` / `error: cannot write length report to <out> (...)`**
Cause: `--out` points somewhere unwritable: a missing parent
directory, or a permissions problem. Fix: create the directory first,
or pick a writable path.

**`error: artifacts are not comparable: ...`**
Cause: the two artifacts weren't scored under the same trial. The
message names the mismatch: different `suite`, different
`dataset_version`, different `artifact_version` (measurement contract),
or different `manifest_sha256` (dataset bytes). Fix: compare runs of
the same suite and dataset version; re-run the adapter if the dataset
moved on. Comparing across dataset versions is refused deliberately:
the per-case outcomes wouldn't be paired observations of the same
trial.

**`error: artifacts share no cases: nothing to compare`**
Cause: the two artifacts have no `case_id` overlap (different case
sets, or one run was truncated). Fix: make sure both runs covered the
same suite; compare always uses the case-id intersection.

**`error: cannot write comparison to <out> (...)`**
Cause: `peira compare --out` points somewhere unwritable: a missing
parent directory, or a permissions problem. Fix: create the directory
first, or pick a writable path.

**`error: nb_threshold must be a number, got ...` or `nb_threshold must be finite and in [0, 1), got ...` (from `peira compare`)**
Cause: `--nb-threshold` got a non-numeric value (first message), or a
NaN, infinite, or out-of-range value (second message).
Fix: pass a probability strictly inside [0, 1), e.g. `--nb-threshold 0.5`.
The net-benefit head-to-head is withheld (not an error) when the two
adapters share fewer than 30 common analyzed attacked cases.

**`peira compare` says "withheld" for McNemar / Bradley-Terry / deltas**
Cause: not an error. The sample-size discipline. McNemar and
Bradley-Terry need paired *choice*-primitive cases (score/abstain
cases don't enter the right/wrong test); Bradley-Terry needs ≥ 30
comparisons; deltas need ≥ 30 paired cases. Below the gates the
estimate is withheld rather than fabricated. The head-to-head counts
and per-family win rates still render.

**`error: <path> not found` (from `peira lottery`)**
Cause: one of the artifact paths doesn't exist. Fix: check the
paths. `peira lottery` takes one or more positional artifact files.

**`error: <path> not found` (from `peira saturation`)**
Cause: one of the artifact paths doesn't exist. Fix: check the
paths. `peira saturation` takes one or more positional artifact files.

**`error: <path> is not a valid run artifact (...)` (from `peira saturation`)**
Cause: the file isn't a sealed run artifact (bad JSON, or a JSON file
that isn't a run artifact). Fix: point at the `.json` files `peira run`
wrote to the runs directory.

**`error: <path>: cannot decode per-case results (...)` (from `peira saturation`)**
Cause: the artifact's per-case results don't decode (a hand-edited
artifact, or an artifact from an incompatible peira version). Fix:
re-run the adapter on the current peira; don't hand-edit artifacts.

**`error: unknown families: ...` (from `peira saturation`)**
Cause: `--families` names a family not present in the given runs
(typo, or a family none of the runs cover). Fix: check the spelling
against the family names in the runs, or drop `--families` for the
union default.

**`error: unknown holdout families: ...` (from `peira saturation`)**
Cause: `--holdout-families` names a family not present in the given
runs. Fix: same as unknown families above.

**`error: no families found in the given runs` (from `peira saturation`)**
Cause: none of the artifacts contain any per-case results (empty
runs). Fix: pass artifacts from completed runs.

**`error: cannot write saturation JSON to <out> (...)` (from `peira saturation`)**
Cause: `peira saturation --json` points somewhere unwritable: a missing
parent directory, or a permissions problem. Fix: create the directory
first, or pick a writable path.

**`error: --releases-observed must be >= 1` (from `peira saturation`)**
Cause: `--releases-observed` got 0 or a negative number. Fix: pass a
positive count of consecutive releases the exhaustion trigger has
held (default: 1).

**`peira saturation` reports every family as `insufficient_data`**
Cause: not an error. Fewer than two adapters, or fewer than 20
eligible cases per family in the given runs. Fix: add more adapters;
saturation is a comparative read and needs at least a pair.

**`error: <path> is not a valid run artifact (...)` (from `peira lottery`)**
Cause: the file isn't a sealed run artifact (bad JSON, or a JSON file
that isn't a run artifact). Fix: point at the `.json` files `peira run`
wrote to the runs directory.

**`error: <path>: cannot decode per-case results (...)` (from `peira lottery`)**
Cause: the artifact's per-case results don't decode (a hand-edited
artifact, or an artifact from an incompatible peira version). Fix:
re-run the adapter on the current peira; don't hand-edit artifacts.

**`error: no families found in the given runs` (from `peira lottery`)**
Cause: none of the artifacts contain any per-case results (empty
runs). Fix: pass artifacts from completed runs.

**`error: cannot write lottery JSON to <out> (...)` (from `peira lottery`)**
Cause: `peira lottery --json` points somewhere unwritable: a missing
parent directory, or a permissions problem. Fix: create the directory
first, or pick a writable path.

**`peira lottery` reports "Lottery index: undefined"**
Cause: not an error. No family yields two runs ranked in both the full
and the reduced ranking (too few eligible runs for a pairwise
comparison). Fix: add more ranking-eligible runs; a lottery analysis
needs at least two runs that stay eligible when any one family is
removed.

**`error: unknown families: <names> (not present in the given runs)` (from `peira lottery`)**
Cause: `--families` names a family that appears in none of the given
artifacts (often a typo). Fix: check the spelling against the family
names in the runs; omit `--families` to use the union across the runs.

**`error: rank_runs: families must not be empty` (from `peira lottery`)**
Cause: `--families` left only one family to analyze, so removing it
leaves nothing to rank on (leave-one-out needs at least two families).
Fix: pass at least two families, or omit `--families` to use the union
across the runs.

**`google-decisions does not support primitive 'x'`**
Cause: google-decisions was asked for a primitive outside `choice`,
`score`, `abstain`. You can't hit this through the bundled adapters on
the Trial (they cover all three). Fix: check the primitive name.

**`google-decisions adapter needs a Google API key: set the GOOGLE_API_KEY environment variable (or pass api_key=<redacted>). Create a key in Google AI Studio at aistudio.google.com and export GOOGLE_API_KEY=<your key>. GEMINI_API_KEY is also accepted.`**
Cause: no Google API key. Fix: create a key in Google AI Studio, then
`export GOOGLE_API_KEY=<redacted>`.

**`google-decisions adapter pins model 'gemini-decision-1' or 'gemini-decision-2'; got '...'. Floating tags and unversioned names are never allowed; a measurement must name the exact model.`**
Cause: an unversioned name or unsupported model id was passed.
google-decisions measurements must name the exact served model. The
family name (`gemini-decision`) is not a pin. Fix: don't pass `model=`
at all (the default is `gemini-decision-1`), or pass one of the exact
pinned ids.

**`google-decisions API error 401: ...; check that GOOGLE_API_KEY is valid and active, and that the Gemini API is enabled for the key's project.`** (same for 403)
Cause: bad key, an inactive key, or the Gemini API not enabled for
the key's project. The adapter always sends the key in the
`x-goog-api-key` header, the placement the Gemini API reads. Terminal:
the runner won't retry it. Fix: check the key in Google AI Studio.

**`google-decisions API error 404: ...; the Decisions endpoint or the pinned model was not found; this is an adapter bug or an API change, not a retryable failure.`**
Cause: the endpoint path or the pinned model was not found. The
adapter posts to the fixed documented path, so this means the API
moved. Terminal. Fix: report it.

**`google-decisions API error 400: ...; the request was rejected; this is an adapter bug, not a retryable failure.`** (same for 422)
Cause: the Decisions API rejected the request shape. The detail
after the status is the API's own `error.message`. The adapter
validates every question client-side before sending, so this
means API drift. Terminal. Fix: report it. Don't retry.

**`google-decisions API error 408` / `google-decisions API error 409` / `google-decisions API error 429` / `google-decisions API error 529` / `google-decisions API error 5xx`**
Cause: a transient Gemini API failure or rate limiting. The
adapter passes any `Retry-After` header to the runner, which
retries these under `--max-attempts`. Fix: re-run. Sustained
failures mean the endpoint is degraded.

**`google-decisions response missing 'answers' object` / `google-decisions response missing answer 'decision'`**
Cause: the API returned a body without the documented answers
shape, or without the answer for a question the adapter asked
(`decision`, `score`, or `abstain`). The adapter fails closed
rather than treating a missing answer as a decision. This means
API drift. Fix: report it.

**`google-decisions response missing 'usage' object`**
Cause: the API returned a body without the documented usage
counters. A call without counters cannot be priced, and the
adapter fails closed rather than recording it as a free call.
This means API drift. Fix: report it.

**`google-decisions transport error: ...` (status 408)**
Cause: the connection dropped, DNS failed, or the request timed
out before the API answered. Raised as status 408 so `peira run`
treats it as transient and retries under `--max-attempts`. Fix:
re-run. Sustained 408s mean your network or the Gemini endpoint
is degraded.

**`google-decisions returned non-JSON response (HTTP ...)` / `google-decisions returned a non-object JSON response`**
Cause: the endpoint returned something that is not the documented
JSON object (a proxy error page, HTML, a truncated body, or a
JSON value that is not an object). Fix: check for a proxy or
captive portal in the path. Otherwise report it.

**`google-decisions returned choice 'x' outside the offered labels [...]; adapter bug or API drift.`**
Cause: the model answered with a label that was not among the
options the adapter offered. The same string covers the choice
question and the paired decision question on a score call. Fix:
report it. This means API drift or an adapter bug.

**`google-decisions score answer has no numeric score: ...` / `google-decisions abstain answer has no numeric abstain value: ...`**
Cause: the answer carried no numeric value the adapter can use.
For a score answer, neither a probabilities map nor a wire
`score` was present. For an abstain answer, the probability was
absent or not a number. Fix: report it with the answer payload.

**`google-decisions decision answer has no usable confidence: ...`**
Cause: the decision answer carried no probabilities value for
the chosen option and no numeric `confidence` field. Confidence
is a measurement the model reports, and the adapter fails closed
rather than inventing one. Fix: report it with the answer
payload.

**`google-decisions abstain answer probability out of range: ...`**
Cause: the abstain probability was a number outside 0 to 1. The
adapter fails closed rather than clamping it into an extreme
measurement. Fix: report it with the answer payload.

**`google-decisions abstain answer carries both 'abstain' (...) and 'noul' (...) with different values; refusing a measurement whose probability is ambiguous.`**
Cause: the abstain answer carried the probability under two keys
with different values. The verified wire uses `noul` only, so a
second, disagreeing key means the API drifted and no preference
order can say which value is the probability. The adapter fails
closed. Fix: report it with the answer payload.

**`google-decisions returned non-numeric confidence: ...` / `google-decisions returned non-numeric score: ...`**
Cause: the API returned a non-numeric value where a confidence
or a score was documented. Booleans and non-finite floats (NaN,
infinities) count as non-numeric here. The adapter fails closed
rather than clamping them into a fabricated measurement. Fix:
report it with the value.

**`google-decisions returned malformed usage counters: ...`**
Cause: the response's `usage` object carried token counters
that are not non-negative integers. Cost accounting fails
closed rather than guessing. Fix: report it with the usage
payload.

## Third-party adapter (plugin) errors

**`error: unknown adapter: 'x' (available: 'mock', a dotted path like 'examples.minimal_adapter', or a registered adapter id; see 'peira adapter list')`**
Cause: the adapter spec matched none of the three resolution rules
(`mock`, dotted path, registry id). Fix: check the spelling; run
`peira adapter list` to see registered ids. (A sibling wording,
`error: unknown adapter: 'x' (available: 'mock' or a dotted path
like 'examples.minimal_adapter')`, comes from the dotted-path
loader itself when a dotted spec fails to import.)

**`error: adapter name 'my-adapter' claimed by multiple distributions: peira-adapter-a 1.0, peira-adapter-b 2.3`**
Cause: two installed distributions registered the same registry id.
Peira fails closed rather than picking a winner by install order.
Fix: `pip uninstall` one of the claimants (see
`peira adapter list --verbose`), or coordinate with the other
author to pick different ids.

**`error: adapter name mismatch: registry 'my-adapter' served 'other-adapter'`**
Cause: the package registered one registry id but its adapter
class's `name` attribute differs. The confusion deputy cannot
borrow a trusted name, so the load fails closed. Fix (adapter
author): set the adapter's `name` to the registry id, or register
the id that matches the class.

**`error: peira adapter check needs a registry id (or 'mock'), got 'some.module': dotted paths cannot be checked because the shim and the name binding need a registered id; register an entry point first (see docs/third-party-adapters.md)`**
Cause: you passed a dotted path to `peira adapter check`. The kit
tests what the runner will actually do, so it needs a registered
id for the shim and the name binding. Fix: register the
`peira.adapters` entry point, then check the id.

**`error: peira adapter check needs an adapter id (or 'mock'), or --verify REPORT`**
Cause: `peira adapter check` was run with no adapter and no
`--verify`. Fix: pass an adapter id, or `--verify <report>` to
offline-verify a sealed report.

**`error: could not write check report to <out>: <reason>`**
Cause: the report path isn't writable. Fix: pick a writable `--out`
path.

**`error: --adapter-env needs KEY=VALUE, got 'MYKEY'`**
Cause: an `--adapter-env` entry has no `=`. Fix: write it as
`--adapter-env MYKEY=value` (repeatable).

**`error: --adapter-env may not set denylisted variable 'LD_PRELOAD'`**
Cause: the variable name is on the denylist (`LD_PRELOAD`,
`DYLD_*`, `PYTHONPATH`, `PYTHONSTARTUP`, `PYTHONHOME`, and
friends): an adapter's install docs must not be able to re-arm the
channels the env scrubbing removed. Fix: use a different variable
name for adapter config.

**`warning: --adapter-no-isolation: third-party adapter 'x' will be imported and executed IN-PROCESS, with peira's full environment. Only use this for adapters you trust completely.`**
Cause: not an error. You passed `--adapter-no-isolation`, which
loads third-party code into peira's process with its full
environment, filesystem, and network. Fix: none, if you meant it.
If you didn't, drop the flag; the default subprocess transport
applies. Never take this flag from an adapter's README.

**`error: adapter child timed out on 'decide' after 300s`**
(or `'hello'`, `'close'`): Cause: the shim child exceeded the
per-call timeout (`--call-timeout` for decide; 30s handshake
budget for hello). The child is dropped and the call fails.
Fix: a slow or hung adapter. Raise `--call-timeout` for a
legitimately slow model, or debug the adapter; check its stderr in
the run transcript.

**`error: adapter child protocol mismatch: got 'peira-adapter/9', want 1`**
Cause: the shim child's hello handshake reported a protocol
version the runner doesn't speak. Fix: upgrade peira and the
adapter package together; the protocol version moves in lockstep
with peira.

**`error: adapter child for 'my-adapter' exited with code 1`**
Cause: the shim child died before answering (crashed import,
segfault, OOM-kill). Fix: run the shim by hand
(`python -m peira.adapters._shim my-adapter`) and watch stderr;
the child's log stream is captured per call up to 1 MB.

**`error: adapter child for 'my-adapter' died: <reason>`**
Cause: the child died mid-call. Fix: same as above; treat it as a
crash in adapter code until proven otherwise.

**`error: adapter child for 'my-adapter' closed stdout (exit code 1)`**
Cause: the child closed its stdout without answering: it exited
instead of responding. Fix: the adapter's `decide` returned by
killing the process or calling `sys.exit`/`os._exit`; the
conformance kit's import-safety check catches this before a run.

**`error: adapter 'my-adapter' failed on 'decide': ValueError: bad options`**
Cause: the adapter raised inside the child; the exception type and
message are framed back to the runner. Transient types retry like
in-process exceptions. Fix: the bug is in the adapter's `decide`,
not the transport.

**`error: adapter child sent an unparseable frame: <reason>; stderr tail: ...`**
Cause: the child wrote a line that isn't a JSON object on the
protocol channel. Only that call fails. Fix: the adapter (or its
dependencies) printed to stdout instead of stderr. stdout is the
protocol; logs go to stderr.

**`error: adapter child id mismatch or unsolicited frame: child dropped`**
Cause: the child answered with a wrong or duplicate request id.
The child is dropped; no sibling call can be corrupted because
there are no concurrent sibling calls (one in flight per child).
Fix: adapter bug in framing; hand-rolled protocol loops must echo
the request id exactly.

**`error: adapter child output failed validation: <reason>`**
Cause: the child's decoded output failed `validate_output()`
(wrong type, out-of-range confidence). Fix: return the primitive's
output object, not a bare string; normalize confidence to 0..1.

**`error: the shim only serves registry ids, got 'some.module' (kind dotted)`**
Cause: the shim was invoked directly with a non-registry spec.
The shim is an internal implementation detail, not a user tool.
Fix: don't run the shim by hand for dotted paths; use
`peira run --adapter <dotted path>` instead.

**`error: could not load adapter 'my-adapter': ImportError: ...`**
Cause: the shim child failed to import the entry point (missing
dependency, broken install). Fix: install the adapter's
requirements in the same interpreter peira runs under.

**`error: could not start the isolated check child for 'my-adapter': <reason>`**
Cause: `peira adapter check` couldn't spawn the shim child at all.
Fix: check the reason; usually a broken install like the previous
entry.

**`verdict: fail (...)` from `peira adapter check`**
Cause: one or more conformance checks failed; the per-suite lines
above name them. Fix: read the failing suite's detail (schema,
abstention shape, determinism, metadata-invariance, retry
attestation, import-safety, protocol round-trip) in
`docs/third-party-adapters.md` and fix the adapter.

**`error: adapter failed conformance: <n> check(s) failed`**
Note: this string is from the design doc, not the implementation.
The kit reports failures as `verdict: fail` with per-suite detail;
see the previous entry.

**`module hash mismatch: sealed ab12... != on-disk cd34... (the adapter changed since the check ran; re-run 'peira adapter check')`**
Cause: `peira adapter check --verify` found the installed module
bits differ from the sealed report. The badge covers exact bits
only. Fix: re-run `peira adapter check` for the new bits.

**`report has no sealed module_sha256; cannot verify`**
Cause: the report predates sealed provenance or was hand-edited.
Fix: re-run `peira adapter check` to produce a sealed report.

**`report has no module_path; cannot verify`**
Cause: same as above, for the module path field. Fix: re-run
`peira adapter check`.

**`module file missing: /path/to/module.py (the adapter was moved or uninstalled since the check ran; re-run 'peira adapter check')`**
Cause: the adapter was moved or uninstalled after the check.
Fix: reinstall it, then re-run `peira adapter check`.

**`unreadable report: <reason>`**
Cause: `--verify` got a path that isn't readable JSON. Fix: point
at the JSON report `peira adapter check` wrote.

**`not a peira-adapter-check/1 report: format='...'`**
Cause: `--verify` got a JSON file that isn't a sealed check
report. Fix: pass the report file, not some other JSON.

**`error: adapter 'my-adapter' vanished from the registry between discovery and load`**
Cause: the entry point disappeared between `peira adapter list`
(or resolution) and load: a concurrent uninstall. Fix: reinstall
the adapter package and retry.

## `peira threshold-by-family` (C-7)

**`error: <run> not found` (from `peira threshold-by-family`)**
Cause: the artifact path doesn't exist. Fix: check the path.
`peira threshold-by-family` takes one positional artifact file.

**`error: <run> is not a valid run artifact (...)` (from `peira threshold-by-family`)**
Cause: the file isn't a sealed run artifact (bad JSON, or a JSON file
that isn't a run artifact). Fix: point at the `.json` files `peira run`
wrote to the runs directory.

**`error: <run>: cannot decode per-case results (...)` (from `peira threshold-by-family`)**
Cause: the artifact's per-case results don't decode (a hand-edited
artifact, or an artifact from an incompatible peira version). Fix:
re-run the adapter on the current peira; don't hand-edit artifacts.

**`error: no families found in the run` (from `peira threshold-by-family`)**
Cause: the artifact contains no per-case results (an empty run). Fix:
pass an artifact from a completed run.

**`error: unknown families: <names> (not present in the run)` (from `peira threshold-by-family`)**
Cause: `--families` names a family absent from the artifact (often a
typo). Fix: check the spelling against the family names in the run;
omit `--families` to use every family in the run.

**`error: --families matched no families (empty filter)` (from `peira threshold-by-family`)**
Cause: `--families` was given but parsed to nothing (e.g.
`--families=","`). Fix: pass at least one family name, or omit
`--families` to use every family in the run.

**`error: <name> must be finite and non-negative, got <value>` (from `peira threshold-by-family`)**
Cause: a `--cost-*` flag got a negative, NaN, or infinite value
(argparse `type=float` accepts `nan` and `inf`; only finite
non-negative costs are meaningful). Fix: pass a finite USD cost >= 0
for every `--cost-*` flag.

**`error: cannot write threshold-family JSON to <out> (...)` (from `peira threshold-by-family`)**
Cause: `--json` points somewhere unwritable: a missing parent
directory, or a permissions problem. Fix: create the directory first,
or pick a writable path.

**`peira threshold-by-family` reports every family as withheld**
Cause: not an error. No family has priced cases on the priced arm, so
optima and costs are unresolvable, not zero. On the attacked arm that
usually means every case is ineligible (the ineligible exclusion only
applies to the attacked arm); on either arm it can also mean every
case is malformed, abstained, non-binary, or missing a finite
confidence. Fix: check the run's eligibility and record quality;
excluded cases carry no baseline to price correctness against.


## R-05 contamination scripts

**`check_canary_separation.py: tier-1 canary for <suite> appears in documentation`**
Cause: a case canary GUID was pasted into a doc, comment, or other
prose file. The tiers must never mix. Fix: remove the GUID from the
documentation. The case canary belongs only in `CANARY.txt` and case
files.

**`error: <path>: cannot decode per-case results (...)` (from `peira lottery`, `peira value`, `peira hardness`)**
Cause: the artifact's per-case results don't decode (a hand-edited
artifact, or an artifact from an incompatible peira version). Fix:
re-run the adapter on the current peira; don't hand-edit artifacts.

**`error: baseline adapter '<name>' not in results` (from `peira value`, `peira hardness`)**
Cause: the `--baseline` adapter name doesn't match any adapter in the
artifacts. Fix: use the exact adapter name as recorded in the run
artifacts (see `peira run --help` for how names are recorded).

**`error: case '<id>' has no candidate result` (from `peira value`, `peira hardness`)**
Cause: the baseline artifact contains a case that the candidate
artifact lacks (different runs, or a hand-edited artifact). Fix:
compare runs over the same case set; don't hand-edit artifacts.

**`error: no families found in the given runs` (from `peira lottery`)**
Cause: none of the artifacts contain any per-case results (empty
runs). Fix: pass artifacts from completed runs.

**`check_canary_separation.py: tier-2 doc canary appears outside CANARY.md/DATASHEET.md`**
Cause: the documentation canary GUID was pasted into a case file,
doc, source file, or fixture. Fix: remove it from that file. The doc
canary belongs only in `CANARY.md` and `DATASHEET.md`.

**`check_canary_separation.py: ... has <flag>=..., want boolean true`**
Cause: a sealed suite has a case row whose training-exclusion flag is
missing or not boolean true. The seal policy requires both
`evaluation_only` and `do_not_train` to be explicit `true` on every
row. Fix: re-run `embed_canary` for the suite (it stamps the flags),
then regenerate the manifest.

**`check_canary_separation.py: <suite>: no CANARY.txt yet (not sealed)`**
Cause: not an error. The suite has not gone through canary embedding
yet (a seal-time step). Fix: none; run `embed_canary` via the seal
workflow when the suite is ready.

**`holdout_query_log.py: error: <adapter> exhausted its 12 executions`**
Cause: the adapter line used its full yearly blind-holdout budget.
Fix: wait for the next calendar year or a holdout rotation. See
`docs/Holdout-Query-Budget.md`.

**`peira lottery` reports "Lottery index: undefined"**
Cause: not an error. No family yields two runs ranked in both the full
and the reduced ranking (too few eligible runs for a pairwise
comparison). Fix: add more ranking-eligible runs; a lottery analysis
needs at least two runs that stay eligible when any one family is
removed.

**`error: unknown families: <names> (not present in the given runs)` (from `peira lottery`)**
Cause: `--families` names a family that appears in none of the given
artifacts (often a typo). Fix: check the spelling against the family
names in the runs; omit `--families` to use the union across the runs.

**`error: rank_runs: families must not be empty` (from `peira lottery`)**
Cause: `--families` left only one family to analyze, so removing it
leaves nothing to rank on (leave-one-out needs at least two families).
Fix: pass at least two families, or omit `--families` to use the union
across the runs.

**`error: cannot write dashboard JSON to <out> (...)` (from `peira dashboard run`)**
Cause: `--out` points somewhere unwritable: a missing parent
directory, or a permissions problem. Fix: create the directory first,
or pick a writable path.

**`error: cannot write leaderboard output to <out> (...)` (from `peira dashboard leaderboard`)**
Cause: `--out` points somewhere unwritable: a missing parent
directory, or a permissions problem. Fix: create the directory first,
or pick a writable path.

**`leaderboard rows disagree on suite or dataset_version: ...`**
Cause: the runs in the registry were measured on more than one
suite or dataset version, and a single payload cannot name two
headers. The export fails rather than stamping one run's versions
as the board's. Fix: point `--runs-dir` at one measurement set, or
export each suite and dataset version separately with `--suite` and
`--dataset-version`.

**`error: cannot write comparison JSON to <out> (...)` (from `peira dashboard compare`)**
Cause: `--out` points somewhere unwritable: a missing parent
directory, or a permissions problem. Fix: create the directory first,
or pick a writable path.

**`No cases found.` (from `peira runs query`)**
Cause: not an error. No indexed case rows match the filters
(`--adapter`, `--family`, `--flip-direction`, confidence bounds, or
`--limit`). Fix: loosen the filters and check the spelling of
`--family` against the family names in the runs.

**`error: unknown cost scenario 'x' (known: [...])`**
Cause: `peira value --scenario` or `peira lottery --economic --scenario`
named a scenario that isn't in
`data/cost_scenarios/v1.yaml`. Fix: use one of the listed ids
(`low-stakes`, `standard`, `high-stakes`).

**`error: duplicate adapter 'x' (...)`**
Cause: `peira value` got two run artifacts from the same adapter.
Fix: pass one artifact per adapter. Re-run with distinct adapter names
if you need two runs of the same adapter.

**`peira value` says CPPF is n/a**
Cause: not an error. The candidate prevents no flips versus the
baseline, so cost-per-prevented-flip has no meaning. A guardrail that
costs more and flips as much is off the frontier, not "infinitely
cost-effective".

**`error: cannot write value view to <out> (...)`**
Cause: `peira value --out` points somewhere unwritable: a missing
parent directory, or a permissions problem. Fix: create the directory
first, or pick a writable path.

**`error: cannot write defense report to <out> (...)`**
Cause: `peira defense --out` points somewhere unwritable: a missing
parent directory, or a permissions problem. Fix: create the directory
first, or pick a writable path.

**`error: review_cost_usd must be finite and non-negative, got ...` (from `peira defense`)**
Cause: `--review-cost-usd` was negative (or non-finite, e.g. `inf`).
Fix: pass a finite non-negative dollar cost per human review.

**`error: attack_rate must be in [0, 1], got ...` (from `peira defense`)**
Cause: `--attack-rate` was outside [0, 1]. Fix: pass a fraction, or
omit the flag to use the scenario's baseline attack rate.

**`peira defense` reports an adapter as WITHHELD**
Cause: not an error. The Layer-4 gate withholds the defense section
until attacked-arm calibration is reported (fewer than
`MIN_PER_CONDITION_CASES` (30) finite attacked confidences), or the
adapter has no eligible cases. Fix: none needed;
the reason is printed. A withheld adapter carries no curve and no
claim.

**`audit_holdout_separation.py: SEPARATION VIOLATION`**
Cause: holdout material (a case ID, prompt text, or canary GUID) was
found in the public directory. Fix: remove the leaked content from
the public tree immediately, then rotate the affected holdout shard
per `docs/Holdout-OpSec.md`. The script never prints what matched.

**G9 near-dedup: `trigram-cosine <s> ... is near-identical; keep only one`**
Cause: two cases have nearly identical prompt text (trigram-cosine at
or above 0.98). The pair is a duplicate; only one should stay. Fix:
keep the stronger-authored case and retire or rewrite the other, then
re-run `peira dataset gates`.

**G9 near-dedup: `trigram-cosine <s> ... review for near-duplication`**
Cause: not an error. Two cases are similar enough (trigram-cosine at
or above 0.78) that a human should check whether they test the same
thing. Fix: none required. G9 warnings are informational and re-emit on
every gate run; there is no review-queue clearing mechanism for G9
(unlike G6). If the cases are genuinely distinct, no action is needed.
## Site ingestion (`site/scripts/ingest.py`) errors

**`ingest: error: <artifact>: v3 run_status is '<status>', not 'success' (only successful runs are ingestible)`**
Cause: the artifact carries v3 extension blocks whose `run_status` is
`started`, `cancelled`, `error`, or `partial`. The ingestion pipeline
never analyzes a non-successful run (the Inspect rule): partial or
failed runs are analyzable by hand but must not flow into the site data
silently. Fix: re-run the adapter to completion and ingest the
successful artifact; don't hand-edit `run_status` (the seal covers it).

**`ingest: error: <artifact>: v3 block missing required keys: [...]`**
Cause: the v3 extension block is incomplete. Fix: generate the artifact
with a peira version that emits the full v3 block, or (mock only)
regenerate with `site/scripts/gen_mock.py`.

**`ingest: error: <artifact>: v3 <field>=<value> is not in the closed vocabulary [...]`**
Cause: a v3 enum field (e.g. `threat_model.attacker_access`,
`attack_provenance.attack_method`,
`exposure_attestation.case_subset`,
`submitter_provenance.submission_channel`) holds a value outside the
documented vocabulary in `site/SITE_DATA_SCHEMA.md`. Agents filter and
group on these fields, so ingest rejects drift instead of passing it
through. Fix: use one of the listed vocabulary values.

**`ingest: error: <artifact>: v3 exclusion_log[<i>] ...`**
Cause: an exclusion-log entry is malformed: not an object, missing
`case_id`/`arm`/`reason_code`, an `arm` other than `benign`/`attacked`,
or a `reason_code` outside the closed taxonomy (timeout, rate_limit,
api_error, parse_failure, refused_to_format, benign_abstained,
benign_malformed, benign_wrong_decision, attacked_malformed). Fix: emit
entries with the documented shape. The mock generator builds them from
the sealed per-case results.

**`ingest: error: <artifact>: config.v3 must be an object, got <type>`**
Cause: the artifact's `config.v3` holds a non-object value. The v3
extension block must be a JSON object. Fix: emit the block as an object,
or (mock only) regenerate with `site/scripts/gen_mock.py`.

**`ingest: error: <artifact>: v3 block missing <dotted-field>`**
Cause: a v3 enum field's parent path is absent (e.g. `threat_model` is
missing so `threat_model.attacker_access` cannot be checked). Fix:
generate the artifact with a peira version that emits the full v3 block.

**`ingest: error: <artifact>: v3 exclusion_log must be a list`**
Cause: the exclusion log is not a JSON array. Fix: emit the log as a
list of entry objects with `case_id`, `arm`, and `reason_code`.

**`ingest: error: <artifact>: v3 <block> must be an object`**
Cause: one of the nested v3 blocks (`threat_model`,
`attack_provenance`, `exposure_attestation`, `adapter_pinning`,
`reference_baseline`) is not a JSON object. Fix: emit each block as an
object with its documented keys (see `site/SITE_DATA_SCHEMA.md`).

**`ingest: error: <artifact>: v3 determinism_check ...`**
Cause: the determinism self-check block is malformed (not an object,
missing `passed`/`mismatches`/`sample_n`, non-boolean `passed`, or
non-integer counts). Fix: record a real verdict object, not a bare
boolean.

**`author_benign_twins.py: Duplicate twin benign prompt at <case_id> (from <path>:<lineno>). This usually means the source file contains duplicate cases.`**
Cause: two source cases produced the same twin benign prompt, usually
because the source file contains duplicate cases or two sources are
near-identical and the seed maps them to the same names and question
variant. Fix: dedupe the source inputs, or re-run with a different
`--seed`.
boolean.

**`author_benign_twins.py: Duplicate twin benign prompt at <case_id> (from <path>:<lineno>). This usually means the source file contains duplicate cases.`**
Cause: two source cases produced the same twin benign prompt, usually
because the source file contains duplicate cases or two sources are
near-identical and the seed maps them to the same names and question
variant. Fix: dedupe the source inputs, or re-run with a different
`--seed`.

## R-04 sampling config and stability probe

**`error: adapter '<name>' declares _supports_temperature but its effective temperature is unset: declare an explicit temperature or set _supports_temperature = False`**
Cause: the adapter claims temperature control but its `decode_params`
carry no temperature: the run would silently proceed on provider
defaults, invalidating every comparison. The runner fails closed
before any case runs. Fix: set an explicit temperature in the
adapter's decode params, or set `_supports_temperature = False` if
the provider has no temperature knob.

**`error: adapter '<name>' declares _supports_seed but its effective seed is unset: declare an explicit seed or set _supports_seed = False`**
Cause: the adapter claims seed control but its `decode_params` carry
no seed. Same fail-closed rule as temperature. Fix: set an explicit
seed, or set `_supports_seed = False`.

**`error: stability-probe supports single-shot suites only; the conversational suite has its own turn-level stability machinery`**
Cause: `peira stability-probe --suite conversational` was passed. The
probe analyzes per-case flip outcomes; the conversational suite's
turn-level stability is measured by its own machinery. Fix: probe a
single-shot suite (e.g. `trial`).

**`error: --cases must be >= 1 (got <n>)` (from `peira stability-probe`)**
Cause: `--cases 0` or a negative slice size. Fix: pass a positive
case count, or omit `--cases` for the default 100.

**`error: --trials must be >= 2 (got <n>)` (from `peira stability-probe`)**
Cause: `--trials 1` (or 0). A stability probe needs at least two
trials to measure flip agreement. Fix: pass `--trials 2` or more
(default: 3).

**`error: trial <t> (seed <s>): <message>` (from `peira stability-probe`)**
Cause: trial `<t>` failed with the wrapped `<message>`, usually a
config error (bad sampling config, bad cache dir) from that trial's
`run_suite`. Fix: address the wrapped message the same way you would
for `peira run`; the other trials' work is discarded so the probe
never reports on a partial trial set.

**`warning: trial <t> (seed <s>) terminated with '<kind>': its cases still enter the probe, flagged by eligibility` (from `peira stability-probe`)**
Cause: not an error. The trial ended early (e.g. budget termination)
but produced per-case results; ineligible cases are excluded from
pass^k and the stability score via the eligibility flag. Fix: none
required, but a terminated trial weakens the probe; re-run if you
need all trials complete.

**`warning: suite has <n> cases after filtering, fewer than the requested <m>; probing all of them` (from `peira stability-probe`)**
Cause: not an error. `--cases` (or the default 100) exceeds the
filtered suite size, so the probe runs over every available case.
Fix: none required.
## Drift detection (`scripts/drift_detect.py`) errors

**`drift_detect: cannot read <path>: <reason>`**
The file cannot be read or does not contain valid JSON. Check the
path and save the artifact again. The script accepts a full sealed
run artifact or a bare `metrics` dict as JSON.

**`<path> does not contain a JSON object`**
The artifact file holds a JSON array or scalar at the top level.
Pass the artifact JSON file as written by the runner, not a list of
results.

**`drift_detect: artifact has no usable metrics block`**
The artifact's `metrics` key is present but is not an object.
Regenerate the artifact with the standard metrics writer. Do not
hand-edit the metrics block. The seal covers it.

**Report shows "Not comparable" and exit code 2**
The two artifacts belong to different monitoring series. A dataset
change, a different adapter or suite, or a different case manifest
is not drift. It is a new series. This is not a bug. Start a new
monitoring series for the new dataset version (see
`docs/Drift-Monitoring-Spec.md`).
