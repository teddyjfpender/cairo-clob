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
| [Book lifecycle](scenarios/book.json) | 67 | 43,868,010 | 30,600,631 | 29,713,019 |
| [Trading](scenarios/trade.json) | 46 | 47,476,780 | 32,134,352 | 31,025,686 |
| [Price levels](scenarios/levels.json) | 130 | 146,685,996 | 103,341,129 | 99,708,989 |
| [FIFO queue](scenarios/fifo.json) | 290 | 381,582,218 | 292,027,158 | 284,537,609 |
| [Rejected orders](scenarios/rollback.json) | 18 | 11,201,966 | 10,129,778 | 6,226,931 |
| [Interleaved fills and claims](scenarios/mixed.json) | 922 | 1,555,277,610 | 1,111,558,107 | 1,078,233,042 |
| **Total** | **1,473** | **2,186,092,580** | **1,579,791,155** | **1,529,445,276** |

Only the first two workloads guided the search. Each file starts with fresh local state. The 922-call sequence heavily weights FIFO claims. The aggregate savings depend on this call mix.

The runner checks expected returns and panics, ordered effects and syscall charges. It ignores absolute gas balances at syscall boundaries. Each selected call must cost at most its baseline. The source alone has one known regression. Rejecting a zero-unit order in the rollback workload costs 2,336,676 gas versus 2,244,242 originally. The checked class uses 243,307 on that call.

## What is verified

The checker covers the Sierra step from the source build to the selected class across 67 entry points under value-level Sierra semantics, until the input program runs out of gas. The original-to-source comparison is empirical. A changed source digest stops replay so the old receipt cannot be silently reused for another build.

These local runs seed a lock and give each call a high gas budget. They exclude external hook execution, real token transfers, transaction validation, settlement and network pricing. Use the controller tests for local token flows. The 264-order stress sequence does not cover a full 32,768-slot queue rollover.
