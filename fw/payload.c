// Self-contained payload that is loaded into the self-repaired TRIAD memory and executed from there: xorshift
// fill, insertion sort, byte-wise buffer reversal and a checksum.  No multiplication, division or calls.
// Compiled twice from this source: linked at 0x1000_0000 (payload.ld) and, as payload_ref, into the boot image.
#include <stdint.h>

static uint32_t arr[32];
static uint8_t  buf[16];

__attribute__((section(".text.payload"), noinline))
uint32_t payload(uint32_t seed)
{
    uint32_t x = seed ? seed : 1u;
    for (int i = 0; i < 32; i++) {
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        arr[i] = x;
    }
    for (int i = 1; i < 32; i++) {
        uint32_t v = arr[i];
        int j = i - 1;
        while (j >= 0 && arr[j] > v) {
            arr[j + 1] = arr[j];
            j--;
        }
        arr[j + 1] = v;
    }
    for (int i = 0; i < 16; i++)
        buf[i] = (uint8_t)(arr[i] >> 3);
    for (int i = 0; i < 8; i++) {
        uint8_t t = buf[i];
        buf[i] = buf[15 - i];
        buf[15 - i] = t;
    }
    uint32_t sum = 0;
    for (int i = 0; i < 32; i++)
        sum = ((sum << 5) | (sum >> 27)) ^ arr[i];
    for (int i = 0; i < 16; i++)
        sum = ((sum << 3) | (sum >> 29)) ^ buf[i];
    return sum;
}
