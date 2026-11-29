// Verilator scoreboard of TRIAD-L: per chip the manufacturing BIST (checked as in mass_main.cpp), a fill,
// quiet episodes (injections, one pass without traffic checked event by event against
// model/triad/scrub.py, full read-back) and busy episodes (random user traffic while passes run, scoreboard
// on every read, then two quiet passes and a full read-back).  Script format: model/analysis/rtl_life_vectors.py.
// Usage: Vtriad_life_top <vectors> <coverage.dat>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <fstream>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "Vtriad_life_top.h"
#include "Vtriad_life_top___024root.h"
#include "verilated.h"
#include "verilated_cov.h"

#ifndef PBITS
#error "define PBITS"
#endif
#ifndef NROWS
#error "define NROWS"
#endif
#ifndef AW
#define AW 8
#endif
#ifndef DW
#define DW 24
#endif
static const int PARTS = 1 << PBITS;
static const int WORDS = 1 << AW;
static const int CW    = DW + (DW == 24 ? 6 : 7);
static const int SELW  = (DW == 24 ? 6 : 7);
static const uint32_t DMASK = DW >= 32 ? 0xFFFFFFFFu : (1u << DW) - 1;
#if AW == 8 && DW == 24
#define SRAM_MEMBER(n) triad_life_top__DOT__u_mem__DOT__g_real__DOT__u_sram__DOT__u_core__DOT__##n
#else
#define SRAM_MEMBER(n) triad_life_top__DOT__u_mem__DOT__g_generic__DOT__u_sram__DOT__u_core__DOT__##n
#endif

static Vtriad_life_top* top;
static Vtriad_life_top___024root* r;
static uint64_t cycles = 0;
static std::vector<std::pair<int, int>> evs;   // events seen since the last clear (addr, kind)
static long dones = 0;

static void tick() {
    top->clk = 1; top->eval();
    top->clk = 0; top->eval();
    ++cycles;
    if (top->ev_valid) evs.push_back({(int)top->ev_addr, (int)top->ev_kind});
    if (top->scrub_done) ++dones;
}

template <std::size_t N> static uint64_t field(const VlWide<N>& w, int lo, int n) {
    uint64_t v = 0;
    for (int i = 0; i < n; ++i) v |= (uint64_t)((w[(lo + i) / 32] >> ((lo + i) % 32)) & 1U) << i;
    return v;
}
template <typename T> static uint64_t field(T v, int lo, int n) {
    return (uint64_t(v) >> lo) & ((1ULL << n) - 1);
}
template <std::size_t N> static void flipbit(VlWide<N>& w, int bit) { w[bit / 32] ^= 1U << (bit % 32); }
template <typename T> static void flipbit(T& v, int bit) { v = (T)(uint64_t(v) ^ (1ULL << bit)); }

static uint64_t xs = 0x9E3779B97F4A7C15ULL;
static uint32_t rnd() { xs ^= xs << 13; xs ^= xs >> 7; xs ^= xs << 17; return (uint32_t)(xs >> 16); }

static std::vector<uint32_t> logical;
static long busy_reads = 0, busy_soft = 0, busy_prom = 0, busy_hard = 0, busy_ue = 0;

static void user_write(int a, uint32_t d) {
    top->req_en = 1; top->req_we = 1; top->req_addr = a; top->req_wdata = d;
    tick();
    top->req_en = 0; top->req_we = 0;
    tick();
    logical[a] = d;
}

// read every word and compare with `logical`, skipping the listed addresses
static std::string read_all(const std::set<int>& skip) {
    for (int a = 0; a < WORDS; ++a) {
        if (skip.count(a)) continue;
        top->req_en = 1; top->req_we = 0; top->req_addr = a;
        tick();
        top->req_en = 0;
        tick();
        tick();
        if (!top->rvalid) return "rvalid at " + std::to_string(a);
        if (top->rdata != logical[a]) return "read data at " + std::to_string(a);
        if (top->rd_ue) return "uncorrectable flag at " + std::to_string(a);
    }
    return "";
}

// one pass without user traffic; events are left in `evs`
static bool run_pass(int promote, long guard_max = 60000) {
    evs.clear();
    long d0 = dones;
    top->cfg_promote = promote;
    top->scrub_start = 1;
    int n = 0;
    while (!top->scrub_busy && n < 50) { tick(); ++n; }
    top->scrub_start = 0;
    if (!top->scrub_busy && dones == d0) return false;
    long g = 0;
    while (dones == d0 && g < guard_max) { tick(); ++g; }
    tick();
    return dones != d0;
}

int main(int argc, char** argv) {
    if (argc < 3) { std::fprintf(stderr, "usage: %s vectors coverage.dat\n", argv[0]); return 2; }
    Verilated::commandArgs(argc, argv);
    top = new Vtriad_life_top;
    r = top->rootp;
    std::ifstream in(argv[1]);
    if (!in) { std::fprintf(stderr, "cannot open %s\n", argv[1]); return 2; }
    top->clk = 0; top->rst_n = 0; top->bist_start = 0; top->cfg_k = 0; top->req_en = 0; top->req_we = 0;
    top->req_addr = 0; top->req_wdata = 0; top->sig_shift = 0; top->sig_in = 0;
    top->scrub_start = 0; top->cfg_promote = 0;
    top->eval();
    logical.assign(WORDS, 0);

    std::string line;
    long chips = 0, mismatches = 0;
    std::string why;
    bool in_chip = false;
    int chip_k = 0;
    auto finish_chip = [&]() {
        if (!in_chip) return;
        ++chips;
        if (!why.empty()) {
            if (++mismatches <= 20) std::fprintf(stderr, "MISMATCH chip %ld: %s\n", chips, why.c_str());
        }
        why.clear();
        in_chip = false;
    };
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        std::istringstream ss(line);
        std::string tag;
        ss >> tag;
        if (tag == "CHIP") {
            finish_chip();
            in_chip = true;
            long reset, k, nf, rep, ecc, nsp, necc, v;
            ss >> reset >> k >> nf;
            for (int a = 0; a < WORDS; ++a) { r->SRAM_MEMBER(sa0)[a] = 0; r->SRAM_MEMBER(sa1)[a] = 0; }
            for (long i = 0; i < nf; ++i) {
                uint64_t a, s0, s1;
                ss >> a >> s0 >> s1;
                r->SRAM_MEMBER(sa0)[a] = s0;
                r->SRAM_MEMBER(sa1)[a] = s1;
            }
            ss >> rep >> ecc >> nsp;
            std::set<int> spare;
            for (long i = 0; i < nsp; ++i) { ss >> v; spare.insert((int)v); }
            std::vector<int> c0(PARTS), c1(PARTS);
            for (int p = 0; p < PARTS; ++p) ss >> c0[p] >> c1[p];
            ss >> necc;
            for (long i = 0; i < necc; ++i) ss >> v;
            if (!ss) { std::fprintf(stderr, "bad chip line\n"); return 2; }
            chip_k = (int)k;
            top->bist_start = 0; top->req_en = 0; top->req_we = 0; top->cfg_k = (uint8_t)k;
            top->scrub_start = 0; top->cfg_promote = 0;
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
            if (guard > 20000000) why = "BIST timeout";
            else if (top->bist_pass != 1 || top->stat_fail_code != 0) why = "BIST expected pass";
            else if (top->stat_ecc_words != ecc) why = "ecc word count";
            else if (top->stat_spare_words != nsp) why = "spare word count";
            else {
                for (int p = 0; p < PARTS && why.empty(); ++p) {
                    uint64_t e0 = field(r->triad_life_top__DOT__u_dpath__DOT__sel0_flat, SELW * p, SELW);
                    uint64_t e1 = field(r->triad_life_top__DOT__u_dpath__DOT__sel1_flat, SELW * p, SELW);
                    int g0 = (e0 & (1ULL << (SELW - 1))) ? (int)(e0 & ((1ULL << (SELW - 1)) - 1)) : -1;
                    int g1 = (e1 & (1ULL << (SELW - 1))) ? (int)(e1 & ((1ULL << (SELW - 1)) - 1)) : -1;
                    if (g0 != c0[p] || g1 != c1[p]) why = "steering table";
                }
                std::set<int> got;
                for (int i = 0; i < NROWS; ++i)
                    if (field(r->triad_life_top__DOT__u_dpath__DOT__sw_valid, i, 1))
                        got.insert((int)field(r->triad_life_top__DOT__u_dpath__DOT__sw_addr, AW * i, AW));
                if (why.empty() && got != spare) why = "spare word addresses";
                if (why.empty() && (top->stat_soft || top->stat_promoted || top->stat_ecc_field || top->budget_alarm ||
                                    top->scrub_ue || top->scrub_busy))
                    why = "scrub statistics not cleared by the BIST";
            }
            continue;
        }
        if (!why.empty()) continue;   // the rest of a failed chip is skipped
        if (tag == "FILL") {
            for (int a = 0; a < WORDS; ++a) { uint64_t d; ss >> d; user_write(a, (uint32_t)d); }
        } else if (tag == "W") {
            uint64_t a, d; ss >> a >> d; user_write((int)a, (uint32_t)d);
        } else if (tag == "FLIP") {
            uint64_t a, m; ss >> a >> m;
            for (int b = 0; b < 64; ++b) if (m >> b & 1) flipbit(r->SRAM_MEMBER(mem)[a], b);
        } else if (tag == "FLIPS") {
            int i, bit; ss >> i >> bit;
            flipbit(r->triad_life_top__DOT__u_dpath__DOT__sw_data, CW * i + bit);
        } else if (tag == "HARD") {
            uint64_t a, s0, s1; ss >> a >> s0 >> s1;
            r->SRAM_MEMBER(sa0)[a] = s0;
            r->SRAM_MEMBER(sa1)[a] = s1;
        } else if (tag == "QPASS") {
            int promote, nev; ss >> promote >> nev;
            std::vector<std::pair<int, int>> exp(nev);
            for (auto& e : exp) ss >> e.first >> e.second;
            int pass_ecc, alarm, cum_soft, cum_prom, ue, ue_addr, nsp;
            ss >> pass_ecc >> alarm >> cum_soft >> cum_prom >> ue >> ue_addr >> nsp;
            std::vector<int> sp(nsp);
            for (auto& s : sp) ss >> s;
            if (!ss) { std::fprintf(stderr, "bad QPASS line\n"); return 2; }
            if (!run_pass(promote)) { why = "pass did not finish"; continue; }
            if (evs != exp) {
                why = "event list (rtl " + std::to_string(evs.size()) + " events, model " + std::to_string(nev) + ")";
                for (size_t i = 0; i < evs.size() && i < exp.size(); ++i)
                    if (evs[i] != exp[i]) { why += " first diff at " + std::to_string(i) + ": rtl " + std::to_string(evs[i].first) + "/" + std::to_string(evs[i].second) + " model " + std::to_string(exp[i].first) + "/" + std::to_string(exp[i].second); break; }
            }
            else if (top->stat_ecc_field != pass_ecc) why = "stat_ecc_field";
            else if (top->budget_alarm != alarm) why = "budget_alarm";
            else if (top->stat_soft != cum_soft) why = "stat_soft";
            else if (top->stat_promoted != cum_prom) why = "stat_promoted";
            else if (top->scrub_ue != ue) why = "scrub_ue";
            else if (ue && top->scrub_ue_addr != ue_addr) why = "scrub_ue_addr";
            else if (top->stat_spare_words != nsp) why = "spare count after the pass";
            else {
                for (int i = 0; i < nsp && why.empty(); ++i)
                    if (!field(r->triad_life_top__DOT__u_dpath__DOT__sw_valid, i, 1) ||
                        (int)field(r->triad_life_top__DOT__u_dpath__DOT__sw_addr, AW * i, AW) != sp[i])
                        why = "spare table order";
            }
        } else if (tag == "RDALL") {
            int n; ss >> n;
            std::set<int> skip;
            for (int i = 0; i < n; ++i) { int a; ss >> a; skip.insert(a); }
            why = read_all(skip);
        } else if (tag == "BUSY") {
            uint64_t seed; int density, mode, promote, ncyc, ninj;
            ss >> seed >> density >> mode >> promote >> ncyc >> ninj;
            for (int i = 0; i < ninj; ++i) {
                int type; uint64_t a, s0, s1, m; ss >> type >> a >> s0 >> s1 >> m;
                if (type == 0) { for (int b = 0; b < 64; ++b) if (m >> b & 1) flipbit(r->SRAM_MEMBER(mem)[a], b); }
                else { r->SRAM_MEMBER(sa0)[a] = s0; r->SRAM_MEMBER(sa1)[a] = s1; }
            }
            if (!ss) { std::fprintf(stderr, "bad BUSY line\n"); return 2; }
            xs = seed * 0x9E3779B97F4A7C15ULL + 1;
            int ue_before = top->scrub_ue;
            std::deque<uint32_t> pend;
            evs.clear();
            top->cfg_promote = promote;
            int gap = 0;
            for (int c = 0; c < ncyc && why.empty(); ++c) {
                if (mode == 1) top->scrub_start = 1;
                else if (!top->scrub_busy && gap-- <= 0) { top->scrub_start = 1; gap = rnd() % 50; }
                else top->scrub_start = 0;
                top->req_en = 0; top->req_we = 0;
                if ((int)(rnd() % 100) < density) {
                    int ptr = (int)r->triad_life_top__DOT__u_scrub__DOT__a;
                    int a = (rnd() & 1) ? ((ptr + (int)(rnd() % 9) - 4) & (WORDS - 1)) : (int)(rnd() % WORDS);
                    top->req_en = 1; top->req_addr = a;
                    if (rnd() & 1) {
                        uint32_t d = rnd() & DMASK;
                        top->req_we = 1; top->req_wdata = d; logical[a] = d;
                    } else {
                        pend.push_back(logical[a]);
                    }
                }
                tick();
                if (top->rvalid) {
                    if (pend.empty()) { why = "rvalid without a read"; break; }
                    uint32_t e = pend.front(); pend.pop_front(); ++busy_reads;
                    if (top->rdata != e) why = "busy read data";
                    else if (top->rd_ue) why = "busy uncorrectable flag";
                }
            }
            top->req_en = 0; top->req_we = 0; top->scrub_start = 0;
            for (int i = 0; i < 6 && why.empty(); ++i) {
                tick();
                if (top->rvalid) {
                    if (pend.empty()) { why = "rvalid without a read"; break; }
                    uint32_t e = pend.front(); pend.pop_front(); ++busy_reads;
                    if (top->rdata != e) why = "busy read data";
                    else if (top->rd_ue) why = "busy uncorrectable flag";
                }
            }
            if (!why.empty()) continue;
            for (auto& e : evs) {
                if (e.second == 0) ++busy_soft; else if (e.second == 1) ++busy_prom; else if (e.second == 2) ++busy_hard; else ++busy_ue;
                if (e.second == 3) why = "UE event during busy episode";
            }
            if (!why.empty()) continue;
            for (long g = 0; top->scrub_busy && g < 100000; ++g) tick();
            if (top->scrub_busy) { why = "scrub does not stop"; continue; }
            if (!run_pass(promote)) { why = "quiet pass A did not finish"; continue; }
            for (auto& e : evs) if (e.second == 3) why = "UE event in quiet pass A";
            if (!why.empty()) continue;
            if (!run_pass(promote)) { why = "quiet pass B did not finish"; continue; }
            int hard = 0;
            for (auto& e : evs) {
                if (e.second == 2) ++hard; else why = "pass B event of kind " + std::to_string(e.second) + " (I3)";
            }
            if (!why.empty()) continue;
            if (hard != (int)top->stat_ecc_field) { why = "pass B hard count differs from stat_ecc_field (I3)"; continue; }
            if (!ue_before && top->scrub_ue) { why = "scrub_ue set in a busy episode"; continue; }
            why = read_all({});
        } else {
            std::fprintf(stderr, "unknown command %s\n", tag.c_str());
            return 2;
        }
    }
    finish_chip();
    top->final();
    VerilatedCov::write(argv[2]);
    std::printf("maps %ld mismatches %ld cycles %llu\n", chips, mismatches, (unsigned long long)cycles);
    std::printf("busy reads %ld soft %ld promoted %ld hard %ld ue %ld\n", busy_reads, busy_soft, busy_prom, busy_hard, busy_ue);
    (void)chip_k;
    delete top;
    return mismatches ? 1 : 0;
}
