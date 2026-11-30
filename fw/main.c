// TRIAD-SoC firmware: self-test and repair of the TRIAD memory, payload load and execution from the repaired memory,
// in-field scrubbing phase.  All output goes through the UART.  No libc, no multiplication or division.
#include "soc.h"

extern const uint8_t payload_blob[];
extern const uint8_t payload_blob_end[];

static void putc_(char c)
{
    while (REG(UART_ADDR) & 1u) {}
    REG(UART_ADDR) = (uint32_t)(uint8_t)c;
}

static void puts_(const char *s)
{
    while (*s) putc_(*s++);
}

static void print_dec(uint32_t v)
{
    static const uint32_t p10[10] = {1000000000u, 100000000u, 10000000u, 1000000u, 100000u, 10000u, 1000u, 100u, 10u, 1u};
    int started = 0;
    for (int i = 0; i < 10; i++) {
        uint32_t d = 0;
        while (v >= p10[i]) { v -= p10[i]; d++; }
        if (d || started || i == 9) { putc_((char)('0' + d)); started = 1; }
    }
}

static void print_hex(uint32_t v)
{
    int started = 0;
    for (int s = 28; s >= 0; s -= 4) {
        uint32_t d = (v >> s) & 15u;
        if (d || started || s == 0) { putc_((char)(d < 10 ? '0' + d : 'a' + d - 10)); started = 1; }
    }
}

static void halt(void)
{
    puts_("HALT\n");
    for (;;) {}
}

static void fail_halt(void)
{
    GPIO = 0xEE;
    halt();
}

static const char *ev_name(uint32_t kind)
{
    return kind == 0 ? "SOFT" : kind == 1 ? "PROMOTED" : kind == 2 ? "HARD_ECC" : "UE";
}

static void print_events(void)
{
    for (;;) {
        uint32_t v = CSR(CSR_EVENT);
        if (!(v >> 31)) break;
        puts_("EV ");
        puts_(ev_name((v >> 8) & 3u));
        puts_(" addr=");
        print_hex(v & 0xFFu);
        putc_('\n');
    }
}

// the repair signature, rotated through the SIG register, printed MSB first as ceil(L/4) hex digits
static void print_sig(void)
{
    puts_("SIG ");
    uint32_t group = SIG_BITS & 3u ? SIG_BITS & 3u : 4u, n = 0, nib = 0;
    for (uint32_t i = 0; i < SIG_BITS; i++) {
        nib = (nib << 1) | (CSR(CSR_SIG) & 1u);
        CSR(CSR_SIG) = 1u;
        if (++n == group) {
            putc_((char)(nib < 10 ? '0' + nib : 'a' + nib - 10));
            nib = 0; n = 0; group = 4u;
        }
    }
    putc_('\n');
}

static uint32_t run_triad(uint32_t seed)
{
    return ((uint32_t (*)(uint32_t))TRIAD_BASE)(seed);
}

static void print_cpu(void)
{
    puts_("CPU corrected=");
    print_dec(CSR(CSR_CPUCE));
    puts_(" uncorrectable=");
    print_dec((CSR(CSR_STATUS) >> 8) & 1u);
    putc_('\n');
}

int main(void)
{
    puts_("TRIAD-SoC boot\n");
    uint32_t gin = GPIO;
    uint32_t k = gin & 31u, infield = (gin >> 5) & 1u, promote = (gin >> 6) & 1u;
    uint32_t ctrl = CTRL_K(k) | (promote ? CTRL_PROMOTE : 0u);

    CSR(CSR_CTRL) = ctrl;
    CSR(CSR_CTRL) = ctrl | CTRL_START;
    (void)*(volatile uint32_t *)TRIAD_BASE;   // the bridge holds this read until the self-test is over
    CSR(CSR_CPUCE) = 0u;                        // the word has no meaning yet: clear the correction count and flags
    while (!(CSR(CSR_STATUS) & ST_DONE)) {}
    uint32_t st = CSR(CSR_STATUS), rep = CSR(CSR_REPAIR);
    puts_("BIST pass=");
    print_dec((st >> 2) & 1u);
    puts_(" code=");
    print_dec((st >> 3) & 3u);
    puts_(" ecc=");
    print_dec(rep & 63u);
    puts_(" spare=");
    print_dec((rep >> 8) & 15u);
    puts_(" K=");
    print_dec(k);
    putc_('\n');
    if (!(st & ST_PASS)) {
        puts_("BIST FAIL: memory rejected, payload not started\n");
        fail_halt();
    }

    print_sig();

    // load the payload and read it back
    uint32_t nwords = (uint32_t)(payload_blob_end - payload_blob) >> 2;
    const uint32_t *src = (const uint32_t *)payload_blob;
    volatile uint32_t *dst = (volatile uint32_t *)TRIAD_BASE;
    for (uint32_t i = 0; i < nwords; i++) dst[i] = src[i];
    for (uint32_t i = 0; i < nwords; i++) {
        if (dst[i] != src[i]) {
            puts_("LOAD FAIL at ");
            print_hex(TRIAD_BASE + (i << 2));
            putc_('\n');
            fail_halt();
        }
    }
    puts_("LOAD ok words=");
    print_dec(nwords);
    putc_('\n');

    // byte and half-word access on a scratch word above the payload image
    volatile uint32_t *sw = (volatile uint32_t *)(TRIAD_BASE + SCRATCH_OFFSET);
    volatile uint8_t *sb = (volatile uint8_t *)(TRIAD_BASE + SCRATCH_OFFSET);
    volatile uint16_t *sh = (volatile uint16_t *)(TRIAD_BASE + SCRATCH_OFFSET);
    *sw = 0xA5A5A5A5u;
    sb[1] = 0x3Cu;
    sh[1] = 0x1234u;
    int byte_ok = (*sw == 0x12343CA5u) && sb[0] == 0xA5u && sb[1] == 0x3Cu && sb[2] == 0x34u && sb[3] == 0x12u &&
                  sh[0] == 0x3CA5u && sh[1] == 0x1234u;
    puts_(byte_ok ? "BYTE ok\n" : "BYTE FAIL\n");

    uint32_t seed = 0x1234u;
    uint32_t ref = payload_ref(seed);
    uint32_t got = run_triad(seed);
    puts_("RUN triad=");
    print_hex(got);
    puts_(" ref=");
    print_hex(ref);
    puts_(got == ref ? " MATCH\n" : " MISMATCH\n");
    print_cpu();

    if (infield) {
        uint32_t c = ctrl | CTRL_SCRUB;
        CSR(CSR_CTRL) = c;
        GPIO = 0xA1;
        uint32_t mism = 0;
        seed = 0x1000u;
        for (int i = 0; i < PAYLOAD_RUNS; i++) {
            if (i == 8) GPIO = 0xA2;
            if (i == 16) GPIO = 0xA3;
            seed += 0x0101u;
            ref = payload_ref(seed);
            got = run_triad(seed);
            if (got != ref) mism++;
            st = CSR(CSR_STATUS);
            if (st & (ST_SUE | ST_CUE)) {
                uint32_t ue = CSR(CSR_UEADDR);
                uint32_t a = (st & ST_SUE) ? (ue & 0xFFu) : ((ue >> 16) & 0xFFu);
                puts_("UNCORRECTABLE scrub=");
                print_dec((st >> 7) & 1u);
                puts_(" addr=");
                print_hex(a);
                puts_(" cpu=");
                print_dec((st >> 8) & 1u);
                putc_('\n');
                CSR(CSR_CPUCE) = 0u;
                (void)*(volatile uint32_t *)(TRIAD_BASE + (a << 2));
                puts_("CPU read addr=");
                print_hex(a);
                puts_(" uncorrectable=");
                print_dec((CSR(CSR_STATUS) >> 8) & 1u);
                putc_('\n');
                // a partial write must not turn the uncorrectable word into a valid one; a full-word write does
                volatile uint32_t *w = (volatile uint32_t *)(TRIAD_BASE + (a << 2));
                CSR(CSR_CPUCE) = 0u;
                *(volatile uint8_t *)w = 0x5Au;
                CSR(CSR_CPUCE) = 0u;
                (void)*w;
                puts_("BYTE store to addr=");
                print_hex(a);
                puts_(": uncorrectable=");
                print_dec((CSR(CSR_STATUS) >> 8) & 1u);
                putc_('\n');
                CSR(CSR_CPUCE) = 0u;
                *w = 0x12345678u;
                CSR(CSR_CPUCE) = 0u;
                (void)*w;
                puts_("WORD store to addr=");
                print_hex(a);
                puts_(": uncorrectable=");
                print_dec((CSR(CSR_STATUS) >> 8) & 1u);
                putc_('\n');
                fail_halt();
            }
        }
        uint32_t p0 = CSR(CSR_PASSES);
        while (CSR(CSR_PASSES) < p0 + 2u) {}
        CSR(CSR_CTRL) = ctrl;
        while (CSR(CSR_STATUS) & ST_SBUSY) {}
        print_events();
        GPIO = 0xA4;
        uint32_t c2 = ctrl | CTRL_LOGHARD;
        CSR(CSR_CTRL) = c2;
        CSR(CSR_CTRL) = c2 | CTRL_SCRUB;
        while (!(CSR(CSR_STATUS) & ST_SBUSY)) {}
        CSR(CSR_CTRL) = c2;
        while (CSR(CSR_STATUS) & ST_SBUSY) {}
        puts_("PASS\n");
        print_events();
        st = CSR(CSR_STATUS);
        uint32_t sc = CSR(CSR_SCRUB);
        puts_("SCRUB soft=");
        print_dec(sc & 255u);
        puts_(" promoted=");
        print_dec((sc >> 8) & 15u);
        puts_(" ecc_field=");
        print_dec((sc >> 16) & 511u);
        puts_(" alarm=");
        print_dec((st >> 6) & 1u);
        puts_(" ue=");
        print_dec((st >> 7) & 1u);
        puts_(" overflow=");
        print_dec((st >> 9) & 1u);
        putc_('\n');
        puts_("LOOP runs=24 mismatches=");
        print_dec(mism);
        putc_('\n');
        print_cpu();
        print_sig();
    }
    puts_("DONE\n");
    GPIO = 0xFF;
    for (;;) {}
}
