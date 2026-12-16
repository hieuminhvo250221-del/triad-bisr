// Verilator comparison of the RTL self-repair on faults beyond stuck-at (stuck-at, transition, coupling, address alias)
// with the functional reference model/triad/faultsim.py (experiment E4).  Vectors: model/analysis/rtl_fm_vectors.py.
// Usage: Vtriad_bisr_top <out.txt> <vector files...>      (layout configuration AW=8 DW=24 PBITS=4 R=2 NBG=6)
// Per die: clear the memory and the fault tables, inject, reset, BIST; compare pass, fail code, stat_ecc_words, steering
// table and spare words in order (code 1: only pass and code).  On a pass: fill and 2000 random operations from the
// xorshift32 stream of the vector, FNV-1a digest of every read (data, ce, ue) against the digest of faultsim's replay.
// Output lines "D idx pass code repaired mismatch wrong ue nce ecc" and a summary.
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

static const int AW = 8, DW = 24, PBITS = 4, NROWS = 2, NFM = 8;
static const int PARTS = 1 << PBITS, WORDS = 1 << AW, SELW = 6, OPS = 2000;
static const uint32_t DMASK = (1u << DW) - 1;
#define CORE(n) triad_bisr_top__DOT__u_mem__DOT__g_real__DOT__u_sram__DOT__u_core__DOT__##n

static Vtriad_bisr_top* top;
static Vtriad_bisr_top___024root* r;
static uint64_t cycles = 0;

static void tick() {
    top->clk = 0; top->eval();   // settle inputs during the low phase: the CLK_GATE latch must see en while clk is low
    top->clk = 1; top->eval();
    top->clk = 0; top->eval();
    ++cycles;
}

template <std::size_t N> static uint64_t field(const VlWide<N>& w, int lo, int n) {
    uint64_t v = 0;
    for (int i = 0; i < n; ++i) v |= (uint64_t)((w[(lo + i) / 32] >> ((lo + i) % 32)) & 1U) << i;
    return v;
}
template <typename T> static uint64_t field(T v, int lo, int n) { return (uint64_t(v) >> lo) & ((1ULL << n) - 1); }

static uint32_t xs32(uint32_t x) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x; }

int main(int argc, char** argv) {
    if (argc < 3) { std::fprintf(stderr, "usage: %s out.txt vectors...\n", argv[0]); return 2; }
    Verilated::commandArgs(argc, argv);
    top = new Vtriad_bisr_top;
    r = top->rootp;
    std::FILE* out = std::fopen(argv[1], "w");
    top->clk = 0; top->rst_n = 0; top->bist_start = 0; top->cfg_k = 0; top->req_en = 0; top->req_we = 0;
    top->req_addr = 0; top->req_wdata = 0; top->sig_shift = 0; top->sig_in = 0;
    top->eval();
    long dies = 0, mism_dies = 0;
    for (int fi = 2; fi < argc; ++fi) {
        std::ifstream in(argv[fi]);
        if (!in) { std::fprintf(stderr, "cannot open %s\n", argv[fi]); return 2; }
        std::string line;
        while (std::getline(in, line)) {
            if (line.empty()) continue;
            std::istringstream ss(line);
            std::string tag; long idx, k, seed;
            ss >> tag >> idx >> k >> seed;
            for (int a = 0; a < WORDS; ++a) {
                r->CORE(mem)[a] = 0; r->CORE(sa0)[a] = 0; r->CORE(sa1)[a] = 0; r->CORE(tf_up)[a] = 0; r->CORE(tf_down)[a] = 0;
            }
            for (int j = 0; j < NFM; ++j) { r->CORE(cp_valid)[j] = 0; r->CORE(al_valid)[j] = 0; }
            auto masks = [&](auto& arr) {
                long n; ss >> n;
                for (long i = 0; i < n; ++i) { uint64_t a, m; ss >> a >> m; arr[a] = m; }
            };
            masks(r->CORE(sa0)); masks(r->CORE(sa1)); masks(r->CORE(tf_up)); masks(r->CORE(tf_down));
            long ncp; ss >> ncp;
            for (long j = 0; j < ncp; ++j) {
                long kind, aw, ab, dir, vw, vb, val; ss >> kind >> aw >> ab >> dir >> vw >> vb >> val;
                r->CORE(cp_valid)[j] = 1; r->CORE(cp_kind)[j] = kind; r->CORE(cp_aw)[j] = aw; r->CORE(cp_ab)[j] = ab;
                r->CORE(cp_dir)[j] = dir; r->CORE(cp_vw)[j] = vw; r->CORE(cp_vb)[j] = vb; r->CORE(cp_val)[j] = val;
            }
            long nal; ss >> nal;
            for (long j = 0; j < nal; ++j) {
                long f, t; ss >> f >> t;
                r->CORE(al_valid)[j] = 1; r->CORE(al_from)[j] = f; r->CORE(al_to)[j] = t;
            }
            r->CORE(fm_enable) = 1;
            long epass, ecode, eecc, nsp; ss >> epass >> ecode >> eecc >> nsp;
            std::vector<int> spares(nsp);
            for (auto& s : spares) ss >> s;
            std::vector<int> c0(PARTS), c1(PARTS);
            for (int p = 0; p < PARTS; ++p) ss >> c0[p] >> c1[p];
            std::string dhex; long nreads;
            ss >> dhex >> nreads;
            if (!ss) { std::fprintf(stderr, "bad vector line (die %ld)\n", idx); return 2; }
            uint64_t edigest = std::stoull(dhex, nullptr, 16);

            top->bist_start = 0; top->req_en = 0; top->req_we = 0; top->cfg_k = (uint8_t)k;
            top->rst_n = 0;
            for (int i = 0; i < 3; ++i) tick();
            top->rst_n = 1;
            tick();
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
            int rpass = top->bist_pass, rcode = top->stat_fail_code, recc = top->stat_ecc_words;
            if (guard > 20000000) why = "timeout";
            else if (rpass != epass) why = "pass";
            else if (rcode != ecode) why = "fail code";
            else if (ecode != 1) {
                if (recc != eecc) why = "ecc words";
                else if ((long)top->stat_spare_words != nsp) why = "spare count";
                else {
                    for (int p = 0; p < PARTS && why.empty(); ++p) {
                        uint64_t e0 = field(r->triad_bisr_top__DOT__u_dpath__DOT__sel0_flat, SELW * p, SELW);
                        uint64_t e1 = field(r->triad_bisr_top__DOT__u_dpath__DOT__sel1_flat, SELW * p, SELW);
                        int g0 = (e0 & (1ULL << (SELW - 1))) ? (int)(e0 & ((1ULL << (SELW - 1)) - 1)) : -1;
                        int g1 = (e1 & (1ULL << (SELW - 1))) ? (int)(e1 & ((1ULL << (SELW - 1)) - 1)) : -1;
                        if (g0 != c0[p] || g1 != c1[p]) why = "steering table";
                    }
                    std::vector<int> got;
                    for (int i = 0; i < NROWS; ++i)
                        if (field(r->triad_bisr_top__DOT__u_dpath__DOT__sw_valid, i, 1))
                            got.push_back((int)field(r->triad_bisr_top__DOT__u_dpath__DOT__sw_addr, AW * i, AW));
                    if (why.empty() && got != spares) why = "spare words / order";
                }
            }
            long wrong = 0, ue = 0, nce = 0;
            if (why.empty() && rpass) {
                uint32_t x = (uint32_t)seed;
                std::vector<uint32_t> ref(WORDS);
                for (int a = 0; a < WORDS; ++a) {
                    x = xs32(x); ref[a] = x & DMASK;
                    top->req_en = 1; top->req_we = 1; top->req_addr = a; top->req_wdata = ref[a];
                    tick();
                }
                top->req_we = 0;
                top->req_en = 0;
                uint64_t h = 0xCBF29CE484222325ULL;
                long reads = 0;
                std::set<int> cew;
                for (int o = 0; o < OPS; ++o) {
                    x = xs32(x); int a = x & (WORDS - 1);
                    x = xs32(x);
                    if (x & 1) {
                        x = xs32(x); ref[a] = x & DMASK;
                        top->req_en = 1; top->req_we = 1; top->req_addr = a; top->req_wdata = ref[a];
                        tick();
                        top->req_en = 0; top->req_we = 0;
                    } else {
                        top->req_en = 1; top->req_we = 0; top->req_addr = a;
                        tick();
                        top->req_en = 0;
                        tick();
                        tick();
                        if (!top->rvalid) { why = "rvalid"; break; }
                        uint32_t d = top->rdata; int ce = top->rd_ce, ue_f = top->rd_ue;
                        uint8_t bytes[5] = {(uint8_t)d, (uint8_t)(d >> 8), (uint8_t)(d >> 16), (uint8_t)(d >> 24), (uint8_t)(ce | ue_f << 1)};
                        for (uint8_t b : bytes) { h ^= b; h *= 0x100000001B3ULL; }
                        ++reads;
                        wrong += (d != ref[a]) && !ue_f;
                        ue += ue_f;
                        if (ce) cew.insert(a);
                    }
                }
                nce = (long)cew.size();
                if (why.empty() && (h != edigest || reads != nreads)) why = "traffic digest";
            }
            ++dies;
            if (!why.empty()) {
                ++mism_dies;
                std::fprintf(stderr, "MISMATCH die %ld K=%ld (%s): rtl pass=%d code=%d ecc=%d spares=%d | model pass=%ld code=%ld ecc=%ld spares=%ld | %s\n",
                             idx, k, why.c_str(), rpass, rcode, recc, (int)top->stat_spare_words, epass, ecode, eecc, nsp, line.substr(0, 200).c_str());
            }
            bool repaired = recc > 0 || top->stat_spare_words > 0;
            for (int p = 0; p < PARTS && !repaired; ++p) {
                uint64_t e0 = field(r->triad_bisr_top__DOT__u_dpath__DOT__sel0_flat, SELW * p, SELW);
                uint64_t e1 = field(r->triad_bisr_top__DOT__u_dpath__DOT__sel1_flat, SELW * p, SELW);
                repaired = (e0 >> (SELW - 1)) & 1 || (e1 >> (SELW - 1)) & 1;
            }
            std::fprintf(out, "D %ld %d %d %d %d %ld %ld %ld %d\n", idx, rpass, rcode, (int)repaired, why.empty() ? 0 : 1, wrong, ue, nce, recc);
        }
    }
    top->final();
    std::fclose(out);
    std::printf("dies %ld mismatches %ld cycles %llu\n", dies, mism_dies, (unsigned long long)cycles);
    delete top;
    return mism_dies ? 1 : 0;
}
