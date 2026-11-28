// Verilator mass regression of TRIAD-M: the RTL against vectors of the multi-memory golden model
// (model/analysis/rtl_mass_multi_vectors.py).  Usage: Vtriad_multi_top <vectors> <coverage.dat>
// The vector format is the one of mass_main.cpp on the virtual address space.  Per map: inject the
// stuck-at faults into the memories, run BIST, compare pass/fail code, ECC-word count, spare-word
// count, every memory's steering table and the pool, then write and read back every word of every
// memory through its own user port (all ports at once; no data error, no uncorrectable flag, ECC
// corrections only on the expected words).  The tick pattern equals mass_main.cpp for one memory.
// Compile-time: NM, AWMAX, R, VAW and per memory i: AWM<i>, BASE<i>, SC<i> (scope of the SRAM model).
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "Vtriad_multi_top.h"
#include "Vtriad_multi_top___024root.h"
#include "verilated.h"
#include "verilated_cov.h"

#ifndef NM
#error "define NM"
#endif
static const int DW = 24;
static const int PW = 32;
static const int SELW = 6;
static const uint32_t DMASK = (1u << DW) - 1;

static const int AWM[4] = {
#ifdef AWM0
    AWM0,
#endif
#ifdef AWM1
    AWM1,
#endif
#ifdef AWM2
    AWM2,
#endif
#ifdef AWM3
    AWM3,
#endif
};
static const int BASE[4] = {
#ifdef BASE0
    BASE0,
#endif
#ifdef BASE1
    BASE1,
#endif
#ifdef BASE2
    BASE2,
#endif
#ifdef BASE3
    BASE3,
#endif
};

#define MP2(g, sc, n) triad_multi_top__DOT__g_mem__BRA__##g##__KET____DOT__u_mem__DOT__##sc##__DOT__u_sram__DOT__u_core__DOT__##n
#define MP(g, sc, n) MP2(g, sc, n)
#define DP(g, n) triad_multi_top__DOT__g_mem__BRA__##g##__KET____DOT__u_dpath__DOT__##n

static Vtriad_multi_top* top;
static Vtriad_multi_top___024root* r;
static uint64_t cycles = 0;

static void tick() {
    top->clk = 1; top->eval();
    top->clk = 0; top->eval();
    ++cycles;
}

template <std::size_t N> static uint64_t field(const VlWide<N>& w, int lo, int n) {
    uint64_t v = 0;
    for (int i = 0; i < n; ++i) v |= (uint64_t)((w[(lo + i) / 32] >> ((lo + i) % 32)) & 1U) << i;
    return v;
}
template <typename T> static uint64_t field(T v, int lo, int n) {
    return (uint64_t(v) >> lo) & ((n >= 64) ? ~0ULL : ((1ULL << n) - 1));
}
template <std::size_t N> static void setf(VlWide<N>& w, int lo, int n, uint64_t val) {
    for (int i = 0; i < n; ++i) {
        uint32_t& word = w[(lo + i) / 32];
        word = (word & ~(1U << ((lo + i) % 32))) | ((uint32_t)((val >> i) & 1U) << ((lo + i) % 32));
    }
}
template <typename T> static void setf(T& v, int lo, int n, uint64_t val) {
    uint64_t mask = ((n >= 64) ? ~0ULL : ((1ULL << n) - 1)) << lo;
    v = (T)((uint64_t(v) & ~mask) | ((val << lo) & mask));
}

static void set_fault(int g, int a, uint32_t s0, uint32_t s1) {
    switch (g) {
#ifdef SC0
    case 0: r->MP(0, SC0, sa0)[a] = s0; r->MP(0, SC0, sa1)[a] = s1; break;
#endif
#ifdef SC1
    case 1: r->MP(1, SC1, sa0)[a] = s0; r->MP(1, SC1, sa1)[a] = s1; break;
#endif
#ifdef SC2
    case 2: r->MP(2, SC2, sa0)[a] = s0; r->MP(2, SC2, sa1)[a] = s1; break;
#endif
#ifdef SC3
    case 3: r->MP(3, SC3, sa0)[a] = s0; r->MP(3, SC3, sa1)[a] = s1; break;
#endif
    default: break;
    }
}

static uint64_t steer_entry(int g, int sel, int lp) {   // sel 0 or 1: entry of local partition lp
    switch (g) {
    case 0: return sel ? field(r->DP(0, sel1_flat), SELW * lp, SELW) : field(r->DP(0, sel0_flat), SELW * lp, SELW);
#if NM > 1
    case 1: return sel ? field(r->DP(1, sel1_flat), SELW * lp, SELW) : field(r->DP(1, sel0_flat), SELW * lp, SELW);
#endif
#if NM > 2
    case 2: return sel ? field(r->DP(2, sel1_flat), SELW * lp, SELW) : field(r->DP(2, sel0_flat), SELW * lp, SELW);
#endif
#if NM > 3
    case 3: return sel ? field(r->DP(3, sel1_flat), SELW * lp, SELW) : field(r->DP(3, sel0_flat), SELW * lp, SELW);
#endif
    default: return 0;
    }
}

static uint64_t xs = 0x9E3779B97F4A7C15ULL;
static uint32_t rnd() { xs ^= xs << 13; xs ^= xs >> 7; xs ^= xs << 17; return (uint32_t)(xs >> 16); }

int main(int argc, char** argv) {
    if (argc < 3) { std::fprintf(stderr, "usage: %s vectors coverage.dat\n", argv[0]); return 2; }
    Verilated::commandArgs(argc, argv);
    top = new Vtriad_multi_top;
    r = top->rootp;
    std::ifstream in(argv[1]);
    if (!in) { std::fprintf(stderr, "cannot open %s\n", argv[1]); return 2; }
    int top_words = 0, total = 0;
    for (int g = 0; g < NM; ++g) {
        if ((1 << AWM[g]) > top_words) top_words = 1 << AWM[g];
        total += 1 << AWM[g];
    }
    const int PARTS = total / 16;
    top->clk = 0; top->rst_n = 0; top->bist_start = 0; top->cfg_k = 0; top->req_en = 0; top->req_we = 0;
    top->req_addr = 0; top->req_wdata = {}; top->sig_shift = 0; top->sig_in = 0;
    top->eval();

    auto mem_of = [&](long va, int& local) {
        for (int g = 0; g < NM; ++g)
            if (va >= BASE[g] && va < BASE[g] + (1 << AWM[g])) { local = (int)(va - BASE[g]); return g; }
        local = 0;
        return -1;
    };
    auto ports = [&](uint32_t en, uint32_t we, const std::vector<uint32_t>& addr, const std::vector<uint32_t>& data) {
        top->req_en = en; top->req_we = we;
        top->req_addr = 0;
        for (int g = 0; g < NM; ++g) setf(top->req_addr, AWMAX * g, AWMAX, addr[g]);
        top->req_wdata = {};
        for (int g = 0; g < NM; ++g) setf(top->req_wdata, DW * g, DW, data[g]);
    };

    std::string line;
    long maps = 0, mismatches = 0;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        std::istringstream ss(line);
        long reset, k, nf, rep, ecc, nsp, necc, v;
        ss >> reset >> k >> nf;
        for (int g = 0; g < NM; ++g)
            for (int a = 0; a < (1 << AWM[g]); ++a) set_fault(g, a, 0, 0);
        for (long i = 0; i < nf; ++i) {
            uint64_t a, s0, s1;
            ss >> a >> s0 >> s1;
            int local, g = mem_of((long)a, local);
            if (g < 0) { std::fprintf(stderr, "bad address %llu\n", (unsigned long long)a); return 2; }
            set_fault(g, local, (uint32_t)s0, (uint32_t)s1);
        }
        ss >> rep >> ecc >> nsp;
        std::set<long> spare, eccw;
        for (long i = 0; i < nsp; ++i) { ss >> v; spare.insert(v); }
        std::vector<int> c0(PARTS), c1(PARTS);
        for (int p = 0; p < PARTS; ++p) ss >> c0[p] >> c1[p];
        ss >> necc;
        for (long i = 0; i < necc; ++i) { ss >> v; eccw.insert(v); }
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
        bool was = top->bist_done;
        long guard = 0;
        for (;;) {
            tick();
            if (top->bist_done && !was) break;
            was = top->bist_done;
            if (++guard > 20000000) break;
        }
        tick();

        std::string why;
        if (guard > 20000000) why = "timeout";
        else if (!rep) {
            if (top->bist_pass != 0 || top->stat_fail_code != 1) why = "expected not repairable";
        } else {
            if (top->bist_pass != 1 || top->stat_fail_code != 0) why = "expected pass";
            else if (top->stat_ecc_words != ecc) why = "ecc word count";
            else if (top->stat_spare_words != nsp) why = "spare word count";
            else {
                for (int g = 0; g < NM && why.empty(); ++g) {
                    int parts = (1 << AWM[g]) / 16, p0 = BASE[g] / 16;
                    for (int lp = 0; lp < parts && why.empty(); ++lp) {
                        uint64_t e0 = steer_entry(g, 0, lp), e1 = steer_entry(g, 1, lp);
                        int d0 = (e0 & (1ULL << (SELW - 1))) ? (int)(e0 & ((1ULL << (SELW - 1)) - 1)) : -1;
                        int d1 = (e1 & (1ULL << (SELW - 1))) ? (int)(e1 & ((1ULL << (SELW - 1)) - 1)) : -1;
                        if (d0 != c0[p0 + lp] || d1 != c1[p0 + lp]) why = "steering table";
                    }
                }
                std::set<long> got;
                for (int i = 0; i < R; ++i)
                    if (field(r->triad_multi_top__DOT__u_pool__DOT__sw_valid, i, 1))
                        got.insert((long)field(r->triad_multi_top__DOT__u_pool__DOT__sw_addr, VAW * i, VAW));
                if (why.empty() && got != spare) why = "spare word addresses";
            }
            if (why.empty()) {
                std::vector<std::vector<uint32_t>> data(NM);
                for (int g = 0; g < NM; ++g) data[g].resize(1 << AWM[g]);
                for (int a = 0; a < top_words; ++a) {
                    uint32_t en = 0;
                    std::vector<uint32_t> ad(NM, (uint32_t)a), da(NM, 0);
                    for (int g = 0; g < NM; ++g)
                        if (a < (1 << AWM[g])) { data[g][a] = rnd() & DMASK; da[g] = data[g][a]; en |= 1u << g; }
                    ports(en, en, ad, da);
                    tick();
                }
                top->req_we = 0;
                for (int a = 0; a < top_words && why.empty(); ++a) {
                    uint32_t en = 0;
                    std::vector<uint32_t> ad(NM, (uint32_t)a), da(NM, 0);
                    for (int g = 0; g < NM; ++g) if (a < (1 << AWM[g])) en |= 1u << g;
                    ports(en, 0, ad, da);
                    tick();
                    top->req_en = 0;
                    tick();
                    tick();
                    for (int g = 0; g < NM && why.empty(); ++g) {
                        if (!(en >> g & 1)) continue;
                        if (!(top->rvalid >> g & 1)) why = "rvalid";
                        else if (field(top->rdata, DW * g, DW) != data[g][a]) why = "read data";
                        else if (top->rd_ue >> g & 1) why = "uncorrectable flag";
                        else if ((top->rd_ce >> g & 1) && !eccw.count(BASE[g] + a)) why = "unexpected ECC correction";
                    }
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
    return 0;
}
