/* Fixture 1: Cortex-M4F single-precision FPU soft-double leak + volatile MMIO RMW bloat.
 * Compile test (when arm-none-eabi-gcc is installed):
 *   arm-none-eabi-gcc -mcpu=cortex-m4 -mfpu=fpv4-sp-d16 -mfloat-abi=hard -O2 -c mcu_soft_double_and_mmio.c -o mcu.o
 */
#include <stdint.h>

typedef struct {
    volatile uint32_t CR1;
    volatile uint32_t SR;
} TIM_Regs;

#define TIM_CEN  (1u << 0)
#define TIM_ARPE (1u << 7)
#define TIM_URS  (1u << 2)

/* BAD: 0.15 / 0.85 double literals force __aeabi_f2d + __aeabi_dmul + __aeabi_dadd + __aeabi_d2f;
 *      3 separate volatile RMW statements emit 3 slow peripheral-bus load/modify/store sequences. */
float isr_filter_bad(TIM_Regs *tim, float sample, float prev) {
    tim->CR1 &= ~TIM_CEN;
    tim->CR1 |= TIM_ARPE;
    tim->CR1 |= TIM_URS;
    return (float)(sample * 0.15 + prev * 0.85);
}

/* GOOD: 0.15f / 0.85f stays in hardware single-precision VFP registers (vfma.f32 / vmul.f32);
 *       coalesced GPR manipulation performs 1 bus read + 1 bus write. */
float isr_filter_good(TIM_Regs *tim, float sample, float prev) {
    uint32_t cr1 = tim->CR1;
    tim->CR1 = (cr1 & ~TIM_CEN) | TIM_ARPE | TIM_URS;
    return sample * 0.15f + prev * 0.85f;
}
