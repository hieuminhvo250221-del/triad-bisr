#!/usr/bin/env bash
# Build the TRIAD-SoC firmware (inside WSL, from the mirror):  bash fw/build.sh
# Writes build/soc/firmware.hex (32-bit words for $readmemh) and copies firmware.hex, the disassembly, the payload
# symbol map and a sha256 file to build/export/soc/.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
OUT=build/soc/fw
mkdir -p "$OUT" build/export/soc
make -C fw OUT="$PWD/$OUT" >/dev/null
riscv64-unknown-elf-objcopy -O binary "$OUT/firmware.elf" "$OUT/firmware.bin"
python3 - "$OUT/firmware.bin" build/soc/firmware.hex <<'PY'
import sys
b = open(sys.argv[1], "rb").read()
b += bytes(-len(b) % 4)
open(sys.argv[2], "w").write("".join(f"{int.from_bytes(b[i:i+4], 'little'):08x}\n" for i in range(0, len(b), 4)))
PY
riscv64-unknown-elf-objdump -d -S "$OUT/firmware.elf" > build/export/soc/firmware.lst
riscv64-unknown-elf-objdump -d "$OUT/payload.elf" > build/export/soc/payload.lst
riscv64-unknown-elf-nm "$OUT/payload.elf" > build/export/soc/payload_map.txt
cp build/soc/firmware.hex build/export/soc/firmware.hex
python3 - "$OUT" build/export/soc/payload_map.txt build/export/soc/firmware_size.csv <<'__FS_END__'
import os, sys
out, nm, dst = sys.argv[1:]
sym = {l.split()[2]: int(l.split()[0], 16) for l in open(nm) if len(l.split()) == 3}
base, limit = sym["payload"], 1008
text_end, bss_end = sym["__payload_text_end"], sym["__payload_bss_end"]
open(dst, "w").write("boot_bytes,payload_bytes,payload_code_words,payload_data_words,payload_limit_bytes\n"
                     f"{os.path.getsize(out + '/firmware.bin')},{os.path.getsize(out + '/payload.bin')},"
                     f"{(text_end - base) // 4},{(bss_end - text_end) // 4},{limit}\n")
__FS_END__
( cd build/export/soc && sha256sum firmware.hex > firmware.sha256 )
echo "boot image: $(stat -c %s "$OUT/firmware.bin") bytes; payload blob: $(stat -c %s "$OUT/payload.bin") bytes"
