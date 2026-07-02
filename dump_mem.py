#!/usr/bin/env python3
"""
dump_mem.py — calisan bir process'in okunabilir bellek bolgelerini tek dosyaya
doker. Sonra: python3 carve_mdl.py <cikti> ile modelleri kes.

Kullanim:
    python3 dump_mem.py <pid> [cikti_dosyasi]
    python3 dump_mem.py $(pgrep -f hl_linux) hl.dump

Notlar:
  * Ayni kullanici veya root olmalisin. Izin hatasi alirsan:
        echo 0 | sudo tee /proc/sys/kernel/yama/ptrace_scope
    veya:  sudo python3 dump_mem.py <pid>
  * Dump sirasinda process'i kisa sure SIGSTOP ile durdurur (tutarli snapshot),
    sonra SIGCONT ile devam ettirir. Durduramzsa yine de canli okur.
"""
import sys, os, signal, time

CHUNK = 1 << 20          # 1 MiB'lik parcalar halinde oku
PAGE  = 4096

def read_region(fd, start, size, out):
    """Bir bolgeyi parca parca oku; okunamayan page'leri atla, geri kalani yaz."""
    written = 0
    off = start
    end = start + size
    while off < end:
        n = min(CHUNK, end - off)
        try:
            buf = os.pread(fd, n, off)
            if not buf:
                break
            out.write(buf)
            written += len(buf)
            off += len(buf)
        except OSError:
            # Bu parca okunamadi -> page page dene, kotu page'leri atla
            base = off
            while off < base + n and off < end:
                try:
                    buf = os.pread(fd, PAGE, off)
                    if buf:
                        out.write(buf)
                        written += len(buf)
                except OSError:
                    pass
                off += PAGE
    return written

def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    pid = sys.argv[1]
    out_path = sys.argv[2] if len(sys.argv) > 2 else f"mem_{pid}.dump"
    maps_path = f"/proc/{pid}/maps"
    mem_path  = f"/proc/{pid}/mem"

    if not os.access(maps_path, os.R_OK):
        print(f"HATA: {maps_path} okunamiyor. PID dogru mu? Yetki (sudo) gerekli mi?", file=sys.stderr)
        sys.exit(1)

    stopped = False
    try:
        os.kill(int(pid), signal.SIGSTOP)   # tutarli snapshot icin durdur
        stopped = True
        time.sleep(0.05)
    except (ProcessLookupError, PermissionError, ValueError):
        pass  # duduramadik, canli okuruz

    regions = 0
    total = 0
    try:
        fd = os.open(mem_path, os.O_RDONLY)
    except OSError as e:
        if stopped:
            os.kill(int(pid), signal.SIGCONT)
        print(f"HATA: {mem_path} acilamadi: {e}\n"
              f"Ipucu: echo 0 | sudo tee /proc/sys/kernel/yama/ptrace_scope", file=sys.stderr)
        sys.exit(1)

    try:
        with open(maps_path) as m, open(out_path, "wb") as out:
            for line in m:
                parts = line.split()
                if len(parts) < 2:
                    continue
                addr, perms = parts[0], parts[1]
                if not perms.startswith("r"):     # sadece okunabilir bolgeler
                    continue
                s, e = addr.split("-")
                start, end = int(s, 16), int(e, 16)
                size = end - start
                if size <= 0:
                    continue
                w = read_region(fd, start, size, out)
                if w > 0:
                    regions += 1
                    total += w
    finally:
        os.close(fd)
        if stopped:
            os.kill(int(pid), signal.SIGCONT)     # process'i her durumda devam ettir

    print(f"Dump tamam: {out_path} ({total} byte, {regions} bolge)")
    print(f"Simdi:  python3 carve_mdl.py {out_path} carved_models")

if __name__ == "__main__":
    main()
