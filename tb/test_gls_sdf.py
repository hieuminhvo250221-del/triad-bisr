# Single-case SDF-annotated GLS (max-corner SDF, see `tb/gls.sh <tag> librelane sdf`).
import cocotb
from test_gls import check_map, CFG


@cocotb.test()
async def one_cell(dut):
    import random
    rng = random.Random(7)
    await check_map(dut, {37: 1 << 5}, 0, rng, "one_cell_sdf")
