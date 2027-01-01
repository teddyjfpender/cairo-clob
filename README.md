# Cairo CLOB

A central limit order book for Starknet. Makers post orders at discrete price ticks. Takers consume available liquidity in price order, with FIFO priority at each tick. An ERC-721 represents ownership of a maker order.

This repository contains the matching engine, trading controller, book viewer and local tests. It has no prediction-market dependencies.

**Experimental software.** These contracts have been tested locally. They have not been independently audited or deployed as part of this project.

## Build and test

Use Scarb **2.22.0** and Starknet Foundry **0.63.0**. The first build downloads the dependencies pinned in [Scarb.lock](Scarb.lock). No wallet, RPC endpoint or Hairy-Cairo installation is needed for these steps.

```sh
git clone https://github.com/teddyjfpender/cairo-clob.git
cd cairo-clob
scarb --release build
snforge test --fuzzer-seed 424242
```

The full suite contains 93 tests. For a quick tour, run the controller's order placement and fill examples.

```sh
snforge test 'controller::test_make::test_make'
snforge test 'controller::test_take::test_take'
```

Scarb writes the BookManager Sierra class to `target/release/clober_cairo_BookManager.contract_class.json`. The package keeps its original `clober_cairo` namespace. The pinned OpenZeppelin manifests may produce warnings about the older `scarb-version` field.

## How an order moves through the book

| Step | What happens | Example |
| --- | --- | --- |
| Open | The book key identifies the token pair, unit size, hooks and fee policies. | [Open a book](src/tests/controller/test_open.cairo) |
| Make | The maker approves quote tokens, posts at a tick and receives an order NFT. | [Post an order](src/tests/controller/test_make.cairo) |
| Take | The taker exchanges base for available quote liquidity subject to a price limit and maximum input. | [Check token balances](src/tests/controller/test_take.cairo) |
| Cancel | The owner reduces the unfilled portion. A partial fill can leave proceeds to claim. | [Cancel after a fill](src/tests/book_manager/test_cancel.cairo) |
| Claim | The owner collects proceeds. An exhausted order can be burned. | [Claim proceeds](src/tests/book_manager/test_claim.cairo) |

## Contracts

| Contract | Purpose | Constructor arguments in order |
| --- | --- | --- |
| [BookManager](src/interfaces/book_manager.cairo) | Owns book state, maker NFTs, locks, fees and currency balances. | `owner`, `default_provider`, `base_uri`, `contract_uri` |
| [Controller](src/interfaces/controller.cairo) | Routes trades, enforces deadlines and settles token transfers. | `book_manager` |
| [BookViewer](src/interfaces/book_viewer.cairo) | Queries liquidity and estimates trade input or output. | `book_manager`, `owner` |

Start with the [controller setup](src/tests/controller/test_make.cairo) for a working integration. The controller asks BookManager for a lock. BookManager calls the [locker](src/interfaces/locker.cairo) back to execute the action. The outermost lock can finish only once all currency deltas are settled.

For implementation details, follow [book operations](src/libraries/book.cairo) into the [price bitmap](src/libraries/tick_bitmap.cairo), [segmented tree](src/libraries/segmented_segment_tree.cairo) and [packed quantities](src/utils/packed_felt252.cairo). The contracts under [mocks](src/mocks) and the external ERC-20 fixture support the tests.

## Performance and verification

The standard release build includes the source optimizations. An optional checked Sierra pass produces a separate BookManager class. Across 1,473 local calls the source build saved **28.52%** and the checked class saved **30.83%** against the same baseline. These figures measure BookManager execution under a seeded lock. They exclude controller settlement, transaction fees and network pricing.

The make path now reuses the price bitmap lookup. The claim path reuses the pending quantity from the order already in memory. Together these changes removed 752 storage reads across the benchmark. The selected class was cheaper on 1,452 calls and tied on 21. The storage result is experimental and depends on the tested paths and gas budgets.

Browse the [commit-by-commit metrics](bench/history.json) or see [the benchmark guide](bench/README.md) for the class hashes, replay commands, workloads and the one source-only regression.

## Provenance

Derived from [Clober's Cairo contracts](https://github.com/clober-dex/clober_cairo) through the private `teddyjfpender/prediction_market_clob` checkout at `d384afa49c7192906193b10b2f186441116b18b6`. The standalone extraction removes the market factory, outcome tokens and market-specific settlement and hooks. It retains generic hooks and token settlement. The test fixtures use Foundry directly.

The source optimizations and checked Sierra candidate were produced with [Hairy-Cairo](https://github.com/teddyjfpender/hairy-cairo). Original attribution is retained. No new license is granted here.
