# Tote Accord

A shop returns nine reusable containers. The depot records eight. Which number should reduce the shop's outstanding balance? Tote Accord keeps the original balance until both parties agree and preserves the discrepancy for review.

[This GenLayer Intelligent Contract](contracts/tote_accord.py) uses a language model to interpret the direction of a completed handoff in a short warehouse note. Deterministic code controls quantities, authorization, ticket versions and arithmetic.

## Inspect a completed round trip

[Studionet contract](https://explorer-studio.genlayer.com/address/0xEeEe8ae7171274CD66bB4Fe045B9e9254bb725bf) · [Deployment](https://explorer-studio.genlayer.com/tx/0x0e27237bc73f5d4e0393cc9afaddcb832919d71f38f38e64becdafa2fb7ddc96) · [Inputs, receipts and view results](examples/studionet.json)

Two separate test accounts signed these five reports under normal consensus.

| Ticket | Signer and note | Status | Outstanding |
| --- | --- | --- | ---: |
| [OUT](https://explorer-studio.genlayer.com/tx/0x5396cde744e0f6d2d9743a78160d64b9ca7ed10c73317df5818512f57bdff9ce) | depot — I handed 24 totes to the shop. | WAITING | 0 |
| [OUT](https://explorer-studio.genlayer.com/tx/0xf39727a733c78d34222878e784fa9616b362ed2ade1a8392114086adce23a4eb) | shop — I received 24 totes from the depot. | POSTED | 24 |
| [RET](https://explorer-studio.genlayer.com/tx/0x92cfa02c2f9cff6a0cc6f4b7be576d5fa3297713ebca5251130ddb1afdfc276c) | shop — I returned 9 totes to the depot. | WAITING | 24 |
| [RET](https://explorer-studio.genlayer.com/tx/0x5fc3ef6545672230eb4fd727b4866289888f6f690fc3241c789b05215f6786ac) | depot — I received 8 totes back from the shop. | MISMATCH | 24 |
| [RET](https://explorer-studio.genlayer.com/tx/0xe10c02fede6d379a093f4e2435a1ca84ecf86bc913bd90eb50e0fa95896ef6ae) | depot — I received 9 totes back from the shop. | POSTED | 15 |

Call `revision(revision_id)` with the final return ID below. Its JSON shows a delta of −9 and a balance of 15. Read its `previous` value with the same method to inspect the mismatch. That entry has a delta of zero.

```text
ac845f669bda08f7a837a950a472ada03f4cd453b638b07a39b1417cd45212ee
```

To check the balance directly, call `outstanding(depot, shop)` with these addresses in order.

- Depot — `0x3ab84361cdB59b9D0253537A2700dccf0c7c636c`
- Shop — `0x93a932C8003B94a528c24B0cc181DA7E890b9134`

## Record a handoff

1. Agree on an ordered pair of distinct nonzero addresses and a fresh ticket for each movement. Tickets are 1–24 uppercase ASCII letters, digits or hyphens, starting with a letter or digit. Use a separate ticket for a return.
2. Read `current(depot, shop, ticket)`. It returns `NEW` for an unused ticket or the latest revision ID.
3. From one of the named accounts, call `report(depot, shop, ticket, expected, note)` with that value as `expected`. Use a first-person note of up to 180 printable ASCII characters with one count from 1 through 9999 followed by `tote` or `totes`. Omit other numbers. Notes are public.
4. Have the counterparty read the latest ID and report their side. Each caller can replace only their own pending report. An empty note withdraws it. A stale ID rejects the update. Every accepted update returns an ID for `revision`, which returns an empty string for an unknown ID.

The contract checks the [message sender](https://docs.genlayer.com/developers/intelligent-contracts/features/messages) before invoking a model. Validators independently classify the text and check exact agreement on `SENT`, `RECEIVED` or `REVIEW`. An invalid model response fails the write. The number comes from the input parser.

| Ticket state | Effect |
| --- | --- |
| WAITING / WITHDRAWN | One usable report or no remaining reports. No balance change. |
| REVIEW | A report needs clarification. No balance change. |
| MISMATCH | Quantities differ or both parties claim the same direction. No balance change. |
| POSTED | Opposite directions agree on quantity. A delivery adds units and a return subtracts units. This ticket is now locked. |

The balance for each ordered pair must stay between 0 and 1,000,000,000. An out-of-range posting reverts. The contract cannot verify physical delivery, establish real-world identities or detect the same event agreed under two ticket numbers. Model classifications can be wrong. Both participants must check what was recorded. No assets are transferred.

Tests include competing edits, over-returns, replay attempts, unauthorized callers, corrections, withdrawal, pair isolation and rollback on validator disagreement.

## Local verification

Run from the repository root using Python 3.12. The initial GenVM bundle download requires network access.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
export GENVM_VERSION=v0.2.16
genvm-lint check contracts/tote_accord.py
python -m pytest -q
```

The 29 tests run in GLSim with controlled responses. The [Studionet record](examples/studionet.json) comes from a separate run with normal consensus. It includes the source SHA-256, transaction hashes, arguments and expected results from finalized state. Use the `reads` array to replay the views without sending a transaction. JSON strings are decoded in the recorded results.
