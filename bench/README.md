# Replaying the BookManager experiment

The release build and the selected Sierra class are two different artifacts. Use the release build to review the Cairo changes. Use the checked class to reproduce the final gas result.

## Run from the repository root

Use Python 3.10 or newer and a matching [Hairy-Cairo](https://github.com/teddyjfpender/hairy-cairo) toolchain with `hc`, `hc-check`, `hc-oracle` and `o2-run` on your PATH. The experiment used Scarb 2.22.0 and the 2.22.0 runner. Ordinary contract tests need only Scarb and Foundry.

```sh
scarb --release build
python3 bench/replay.py --verify-only
python3 bench/replay.py
```

The last command also runs verification. It expands [classes.zip](classes.zip) into a temporary directory, checks all three class digests against [reference.json](reference.json), verifies the Sierra transformation against your release build, then runs each class with the stock compiler. Allow about 110 MiB for the unpacked bundle plus working space.

| Stage | Source |
| --- | --- |
| Baseline | Archived `baseline.contract_class.json` from the original BookManager with Cairo 2.22 compatibility edits |
| Source | Local `target/release/clober_cairo_BookManager.contract_class.json` |
| Selected | Archived `selected.contract_class.json` and its `bundle/` verification witnesses |

The baseline explicitly selects the original two-cell u256 locker write and uses the standard compiler allowlist. The source stage specializes bitmap powers, bit scans, four packed 62-bit quantities and fixed-point tick prices, retaining intermediate rounding. The final pass rewrites Sierra. No CASM edits are involved.

## Expected local execution gas

| Scenario | Calls | Baseline | Source | Selected |
| --- | ---: | ---: | ---: | ---: |
| [Book lifecycle](scenarios/book.json) | 67 | 43,868,010 | 30,220,709 | 29,327,515 |
| [Trading](scenarios/trade.json) | 46 | 47,476,780 | 31,566,864 | 30,450,260 |
| [Price levels](scenarios/levels.json) | 130 | 146,685,996 | 101,449,769 | 97,791,169 |
| [FIFO queue](scenarios/fifo.json) | 290 | 381,582,218 | 290,374,002 | 282,853,270 |
| [Rejected orders](scenarios/rollback.json) | 18 | 11,201,966 | 10,035,656 | 6,175,327 |
| [Interleaved fills and claims](scenarios/mixed.json) | 922 | 1,555,277,610 | 1,098,952,452 | 1,065,502,188 |
| **Total** | **1,473** | **2,186,092,580** | **1,562,599,452** | **1,512,099,729** |

The selected Sierra class hash is `0x019834ef3adfabc0a4fd41733ab43b96a179eabaae44f031cf228c56375195ca`. Its stock compilation uses 76,556 words compared with 65,871 on the original. The selected class saves 17,345,547 gas over the [earlier checked result](https://github.com/teddyjfpender/cairo-clob/tree/a4600c47bece7d35e291d1041d45b802ace5ae44/bench).

The first two workloads guided tuning. The other four helped screen candidates for regressions. Each file starts with fresh local state. The 922-call sequence heavily weights FIFO claims. The aggregate savings depend on this call mix.

The runner checks expected returns and panics, ordered effects and syscall charges. It ignores absolute gas balances at syscall boundaries. Each selected call must cost at most its baseline. The source alone has one known regression. Rejecting a zero-unit order in the rollback workload costs 2,292,895 gas versus 2,244,242 originally. The checked class uses 243,307 on that call.

## Checking storage reuse

The make path reads the bitmap leaf once before deciding whether to set a bit. The claim path passes the pending quantity to a specialized calculation before updating the order. Both the source and selected classes eliminate 752 of the baseline's 36,595 reads across these scenarios.

Replay allows an identical successful read to disappear only within a consecutive run of successful reads in a successful call. The domain, key, value and charge must match. Any other effect ends the window. Writes, events, failed calls and all remaining effects must match in order. The script checks syscall counts and matches all 30 distinct changed trace shapes to [Lean statements](ReadReuse.lean). Run the negative controls and the independent proof check separately with Python and Lean 4.37.1.

```sh
python3 -m unittest discover -s bench
lean bench/ReadReuse.lean
```

The Lean theorem establishes equal ordered state transitions or rollback under a model of deterministic, side-effect-free reads. The proof depends on faithful trace capture and assumes sufficient gas with no observation of the remaining balance. It covers these observed paths. It does not establish equivalence for every order sequence, gas budget or external callback.

## What is verified

The checker covers the Sierra step from the source build to the selected class across 67 entry points under value-level Sierra semantics, until the input program runs out of gas. The original-to-source comparison is empirical. A changed source digest stops replay so the old receipt cannot be silently reused for another build.

These local runs seed a lock and give each call a high gas budget. They exclude external hook execution, real token transfers, transaction validation, settlement and network pricing. Use the controller tests for local token flows. The 264-order stress sequence does not cover a full 32,768-slot queue rollover.

## Commit time series

[history.json](history.json) maps each measured full Git commit ID to its
commit date, Scarb version, workload digest and three stage snapshots.
Sort by `committed_at` and compare matching `workloads_sha256` values.
The `selected` stage is the checked Sierra artifact. The `source` stage
is the standard release build. Savings and per-call comparisons use the
baseline of that same snapshot. For change since the previous commit,
subtract the corresponding raw values across snapshots.

Each stage contains `total`, `scenarios` and `entries` grouped by name.
For example, `stages.selected.entries.claim.gas_p95` uses nearest rank
across all claim invocations including reverts. The lower median is an
observed call. VM steps, memory holes, builtin and syscall counts are sums.
Gas is local execution gas. Code size is recorded once per class.

After committing a new benchmark and verifying its receipt with replay.py,
run the following from the repository root using Python 3.12+ and the same
tools as replay. Use trusted revisions only. The series tool builds a Git
archive, checks the class digests, behavior, effects and gas, and refuses
to overwrite conflicting snapshots. It does not recheck Sierra witnesses.

```sh
python3 bench/series.py HEAD
git add bench/history.json
```

Commit the updated history separately. Documentation-only commits need no
new measurement. The key identifies the source and artifacts under test.
