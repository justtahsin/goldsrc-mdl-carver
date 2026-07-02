#!/usr/bin/env python3
"""
carve_mdl.py — bir bellek dump'ından (veya herhangi bir binary'den) çözülmüş
GoldSrc studio modellerini (.mdl) imzadan bulup kesip çıkarır.

Kullanim:
    python3 carve_mdl.py <dump_dosyasi> [cikti_klasoru]

Nasil calisir:
  studiohdr_t her zaman su 8 byte ile baslar:
      49 44 53 54  0A 00 00 00   ("IDST" + version=10)
  +0x48 offsetinde 'length' (int32 LE) = orijinal dosya boyutu.
  Bu imzayi tarar, length'i okur, mantik kontrolu yapar ve kesip kaydeder.
  Ayni model bellekte birden cok kez bulunabilir -> icerik hash'iyle tekillestirilir.
"""
import sys, os, struct, hashlib

SIG = b"IDST" + bytes([0x0A, 0, 0, 0])   # IDST + version 10
SEQ = b"IDSQ" + bytes([0x0A, 0, 0, 0])   # sequence group dosyalari (isteğe bağlı)
MIN_LEN = 244            # studiohdr_t boyutu (alt sinir)
MAX_LEN = 128 * 1024 * 1024

def printable_name(b):
    # name[64] alani: bir dosya yolu (ascii) + null dolgu olmali
    s = b.split(b"\x00", 1)[0]
    if not s:
        return True  # bos isim de olabilir
    return all(32 <= c < 127 for c in s)

def carve(data, outdir):
    os.makedirs(outdir, exist_ok=True)
    seen = set()
    found = 0
    for sig in (SIG, SEQ):
        start = 0
        while True:
            i = data.find(sig, start)
            if i < 0:
                break
            start = i + 1
            if i + 0x4C > len(data):
                continue
            length = struct.unpack_from("<i", data, i + 0x48)[0]
            name = data[i+8:i+8+64]
            # mantik kontrolleri
            if not (MIN_LEN <= length <= MAX_LEN):
                continue
            if not printable_name(name):
                continue
            avail = len(data) - i
            take = min(length, avail)          # dump kesikse eldekini al
            blob = data[i:i+take]
            h = hashlib.sha1(blob).hexdigest()
            if h in seen:
                continue
            seen.add(h)
            nm = name.split(b"\x00", 1)[0].decode("ascii", "replace")
            base = os.path.basename(nm) if nm else ""
            base = "".join(c for c in base if c.isalnum() or c in "._-") or f"model_{found}"
            if not base.endswith(".mdl"):
                base += ".mdl"
            outpath = os.path.join(outdir, f"{found:03d}_{base}")
            with open(outpath, "wb") as f:
                f.write(blob)
            trunc = " (KESIK - dump yetersiz)" if take < length else ""
            print(f"[+] @0x{i:08X}  len={length}  ad='{nm}'  -> {outpath}{trunc}")
            found += 1
    print(f"\nToplam {found} benzersiz model kesildi -> {outdir}/")
    if found == 0:
        print("Hic model bulunamadi. Dump gercekten decrypt eden process'ten mi alindi?")

def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    dump = sys.argv[1]
    outdir = sys.argv[2] if len(sys.argv) > 2 else "carved_models"
    with open(dump, "rb") as f:
        data = f.read()
    print(f"Dump: {dump} ({len(data)} byte)")
    carve(data, outdir)

if __name__ == "__main__":
    main()
