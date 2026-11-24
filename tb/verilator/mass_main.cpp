// Verilator mass regression: the RTL self-repair against vectors of the golden model
// (model/analysis/rtl_mass_vectors.py).  Usage: Vtriad_bisr_top <vectors> <coverage.dat>
// Per map: inject stuck-at faults, run BIST, compare pass/fail code, ECC-word count, spare-word
// count, steering table and spare-word addresses, then write and read back every word through the
// user port (no data error, no uncorrectable flag, ECC corrections only on the expected words).
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "Vtriad_bisr_top.h"
#include "Vtriad_bisr_top___024root.h"
#include "verilated.h"
#include "verilated_cov.h"

#ifndef PBITS
#error "define PBITS"
#endif
#ifndef NROWS
#error "define NROWS"
#endif
static const int PARTS = 1 << PBITS;

static Vtriad_bisr_top* top;
static uint64_t cycles = 0;

static void tick() {  // one clock period; inputs change after the falling edge, as in the cocotb tests
    top->clk = 1; top->eval();
    top->clk = 0; top->eval();
    ++cycles;
}

template <std::size_t N> static uint32_t field(const VlWide<N>& w, int lo, int n) {
    uint64_t v = 0;
    for (int i = 0; i < n; ++i) v |= (uint64_t)((w[(lo + i) / 32] >> ((lo + i) % 32)) & 1U) << i;
    return (uint32_t)v;
}
static uint32_t field(uint64_t v, int lo, int n) { return (uint32_t)((v >> lo) & ((1ULL << n) - 1)); }

static uint64_t xs = 0x9E3779B97F4A7C15ULL;
static uint32_t rnd() { xs ^= xs << 13; xs ^= xs >> 7; xs ^= xs << 17; return (uint32_t)(xs >> 16); }

int main(int argc, char** argv) {
    if (argc < 3) { std::fprintf(stderr, "usage: %s vectors coverage.dat\n", argv[0]); return 2; }
    Verilated::commandArgs(argc, argv);
    top = new Vtriad_bisr_top;
    auto* r = top->rootp;
    std::ifstream in(argv[1]);
    if (!in) { std::fprintf(stderr, "cannot open %s\n", argv[1]); return 2; }
    top->clk = 0; top->rst_n = 0; top->bist_start = 0; top->cfg_k = 0; top->req_en = 0; top->req_we = 0;
    top->req_addr = 0; top->req_wdata = 0; top->sig_shift = 0; top->sig_in = 0;
    top->eval();

    std::string line;
    long maps = 0, mismatches = 0;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        std::istringstream ss(line);
        long reset, k, nf, rep, ecc, nsp, necc, v;
        ss >> reset >> k >> nf;
        for (int a = 0; a < 256; ++a) {
            r->triad_bisr_top__DOT__u_sram__DOT__sa0[a] = 0;
            r->triad_bisr_top__DOT__u_sram__DOT__sa1[a] = 0;
        }
        for (long i = 0; i < nf; ++i) {
            long a, s0, s1;
            ss >> a >> s0 >> s1;
            r->triad_bisr_top__DOT__u_sram__DOT__sa0[a] = (uint32_t)s0;
            r->triad_bisr_top__DOT__u_sram__DOT__sa1[a] = (uint32_t)s1;
        }
        ss >> rep >> ecc >> nsp;
        std::set<int> spare, eccw;
        for (long i = 0; i < nsp; ++i) { ss >> v; spare.insert((int)v); }
        std::vector<int> c0(PARTS), c1(PARTS);
        for (int p = 0; p < PARTS; ++p) ss >> c0[p] >> c1[p];
        ss >> necc;
        for (long i = 0; i < necc; ++i) { ss >> v; eccw.insert((int)v); }
        if (!ss) { std::fprintf(stderr, "bad vector line %ld\n", maps + 1); return 2; }

        top->bist_start = 0; top->req_en = 0; top->req_we = 0; top->cfg_k = (uint8_t)k;
        if (reset) {
            top->rst_n = 0;
            for (int i = 0; i < 3; ++i) tick();
            top->rst_n = 1;
            tick();
        }
        top->bist_start = 1; tick();
        top->bist_start = 0;
        bool was = top->bist_done;  // rising edge of bist_done, as the cocotb tests wait for
        long guard = 0;
        for (;;) {
            tick();
            if (top->bist_done && !was) break;
            was = top->bist_done;
            if (++guard > 2000000) break;
        }
        tick();

        std::string why;
        if (guard > 2000000) why = "timeout";
        else if (!rep) {
            if (top->bist_pass != 0 || top->stat_fail_code != 1) why = "expected not repairable";
        } else {
            if (top->bist_pass != 1 || top->stat_fail_code != 0) why = "expected pass";
            else if (top->stat_ecc_words != ecc) why = "ecc word count";
            else if (top->stat_spare_words != nsp) why = "spare word count";
            else {
                for (int p = 0; p < PARTS && why.empty(); ++p) {
                    uint32_t e0 = field(r->triad_bisr_top__DOT__u_dpath__DOT__sel0_flat, 6 * p, 6);
                    uint32_t e1 = field(r->triad_bisr_top__DOT__u_dpath__DOT__sel1_flat, 6 * p, 6);
                    int g0 = (e0 & 32) ? (int)(e0 & 31) : -1, g1 = (e1 & 32) ? (int)(e1 & 31) : -1;
                    if (g0 != c0[p] || g1 != c1[p]) why = "steering table";
                }
                std::set<int> got;
                for (int i = 0; i < NROWS; ++i)
                    if (field(r->triad_bisr_top__DOT__u_dpath__DOT__sw_valid, i, 1))
                        got.insert((int)field(r->triad_bisr_top__DOT__u_dpath__DOT__sw_addr, 8 * i, 8));
                if (why.empty() && got != spare) why = "spare word addresses";
            }
            if (why.empty()) {  // user-port check of all 256 words
                uint32_t data[256];
                for (int a = 0; a < 256; ++a) {
                    data[a] = rnd() & 0xFFFFFF;
                    top->req_en = 1; top->req_we = 1; top->req_addr = (uint8_t)a; top->req_wdata = data[a];
                    tick();
                }
                top->req_we = 0;
                for (int a = 0; a < 256 && why.empty(); ++a) {
                    top->req_en = 1; top->req_addr = (uint8_t)a;
                    tick();
                    top->req_en = 0;
                    tick();
                    if (!top->rvalid) why = "rvalid";
                    else if (top->rdata != data[a]) why = "read data";
                    else if (top->rd_ue) why = "uncorrectable flag";
                    else if (top->rd_ce && !eccw.count(a)) why = "unexpected ECC correction";
                }
                top->req_en = 0;
            }
        }
        ++maps;
        if (!why.empty()) {
            if (++mismatches <= 20)
                std::fprintf(stderr, "MISMATCH map %ld (%s): pass=%d code=%d ecc=%d spares=%d | %s\n", maps,
                             why.c_str(), (int)top->bist_pass, (int)top->stat_fail_code,
                             (int)top->stat_ecc_words, (int)top->stat_spare_words, line.c_str());
        }
    }
    top->final();
    VerilatedCov::write(argv[2]);
    std::printf("maps %ld mismatches %ld cycles %llu\n", maps, mismatches, (unsigned long long)cycles);
    delete top;
    return mismatches ? 1 : 0;
}
