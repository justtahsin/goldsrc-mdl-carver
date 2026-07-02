# goldsrc-mdl-carver

Small toolkit for recovering GoldSrc studio models (`.mdl`) from process
memory. Useful when a model file on disk is encrypted/obfuscated but the
engine that renders it must hold a decrypted copy in RAM to draw it — the
tools snapshot a process and carve out any decrypted `IDST`/`IDSQ` studio
headers they find.

Two independent scripts:

- **`dump_mem.py`** — dumps the readable memory regions of a running
  process (via `/proc/<pid>/mem`) to a single file. Reads in 1 MiB chunks,
  falls back to page-by-page reads on partially-unmapped regions instead of
  giving up on the whole region, and briefly `SIGSTOP`s/`SIGCONT`s the
  target for a consistent snapshot.
- **`carve_mdl.py`** — scans any file (a memory dump, a core file, etc.)
  for the GoldSrc `studiohdr_t` signature (`IDST`/`IDSQ` + version `10`),
  validates the embedded length field and name string, and extracts each
  unique match as a standalone `.mdl` file.

## Usage

```bash
# 1. allow reading another process's memory for this session
echo 0 | sudo tee /proc/sys/kernel/yama/ptrace_scope

# 2. find the target process
pgrep -f hl_linux

# 3. dump it
python3 dump_mem.py <pid> out.dump
# (or: sudo python3 dump_mem.py <pid> out.dump)

# 4. carve out any decrypted models found in the dump
python3 carve_mdl.py out.dump carved_models/
```

`carve_mdl.py` works on any binary blob, not just live dumps — core files,
swap files, disk images, etc.

## Why this works

The `studiohdr_t` header format is fixed and well known: it starts with
`IDST` + a 4-byte version (`10`), followed by a 64-byte name field and a
`length` field at offset `0x48` giving the original file size. Any
encryption/obfuscation applied to the file on disk is irrelevant once the
engine has decoded it into this structure in memory — the carver just
looks for that structure.

## Scope / intent

This is a general-purpose memory-forensics and asset-recovery tool. It
does not target, weaken, or bypass any specific encryption scheme — it
only inspects memory you already have read access to (your own processes,
or processes you're authorized to debug). Use it accordingly.

## License

MIT — see [LICENSE](LICENSE).
