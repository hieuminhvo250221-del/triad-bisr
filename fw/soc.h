// TRIAD-SoC firmware: memory map and CSR offsets (docs/11_soc.md, rtl/soc_csr.v)
#ifndef SOC_H
#define SOC_H
#include <stdint.h>

#define TRIAD_BASE 0x10000000u
#define UART_ADDR  0x20000000u
#define CSR_BASE   0x30000000u
#define GPIO_ADDR  0x40000000u

#define REG(a) (*(volatile uint32_t *)(a))
#define CSR(off) REG(CSR_BASE + (off))
#define GPIO REG(GPIO_ADDR)

#define CSR_CTRL   0x00u
#define CSR_STATUS 0x04u
#define CSR_REPAIR 0x08u
#define CSR_SCRUB  0x0Cu
#define CSR_UEADDR 0x10u
#define CSR_EVENT  0x14u
#define CSR_CPUCE  0x18u
#define CSR_SIG    0x1Cu
#define CSR_PASSES 0x20u

#define CTRL_START   (1u << 0)
#define CTRL_SCRUB   (1u << 1)
#define CTRL_PROMOTE (1u << 2)
#define CTRL_LOGHARD (1u << 3)
#define CTRL_K(k)    ((uint32_t)(k) << 8)

#define ST_BUSY   (1u << 0)
#define ST_DONE   (1u << 1)
#define ST_PASS   (1u << 2)
#define ST_SBUSY  (1u << 5)
#define ST_ALARM  (1u << 6)
#define ST_SUE    (1u << 7)
#define ST_CUE    (1u << 8)
#define ST_OVF    (1u << 9)

#define SIG_BITS 242u   /* 2 * SELW * P + (AW + 1) * R for AW = 8, DW = 32, PBITS = 4, R = 2 */
#define SCRATCH_OFFSET 0x3F0u   /* word above the payload image used by the byte/half access test */
#define PAYLOAD_RUNS 24

uint32_t payload(uint32_t seed);
uint32_t payload_ref(uint32_t seed);
#endif
