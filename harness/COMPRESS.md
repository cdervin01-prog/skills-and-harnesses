# Ledger compressor

Runs **every time** a row would hit the ledger. Not optional. Not a model.
A model-compressor spends the tokens this exists to save.

```sh
python3 harness/compress_ledger.py \
  --branch ssh.link \
  --decision prune \
  --evidence 'nc: connect to 192.168.1.8 port 22: Connection refused' \
  --tested 'tcp443, tcp22, icmp' \
  --untested '' \
  --file notes/troubleshoot_ledger.log
```

Rules the script applies:

- one line, pipe table
- `decision` must be `prune|advance|escalate|converge|reopen|suspect` — else `suspect`
- evidence ≤140 chars, branch ≤40, `tested:`/`open:` ≤120 each
- **evidence clip keeps head AND tail** — errors live at the end of a traceback
- `|` is escaped, never stripped — `a|b` in a diff is evidence
- whitespace squashed, no essays, no stack traces in the live row

## Prune gate (G1)

`--untested` names the siblings you did **not** probe. If it is non-empty and
`--decision prune` is passed, the row is **downgraded to `suspect`** and the
script exits **2** with the sibling list on stderr.

There is no attempt count. Three shallow probes are not coverage; `untested:` empty
is the gate. A branch with a live sibling stays `open` even when a claim inside it dies.

## The row carries its own resurrection path

```
| ts | branch | decision | evidence |
```

`--untested` becomes `open:` in the evidence column, so the next turn can tell the
difference between "tested everything, dead" and "tested three of six."

Harness law: raw chat does not append. Only compressor output appends.
Working-set inject uses the compressed file, never the conversation.
