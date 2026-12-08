/* D86B alternative app_main for the pinned D68 project. Read-only preflight. */
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#include "sdkconfig.h"
#include "esp_cpu.h"
#include "soc/hp_sys_clkrst_reg.h"
#include "soc/trace_reg.h"

#if !CONFIG_IDF_TARGET_ESP32S31 || !CONFIG_ESP_MAIN_TASK_AFFINITY_CPU0 || !CONFIG_ESP_CONSOLE_UART
#error "D86B requires the S31 CPU0-pinned main task and UART console"
#endif

#define CHECK(symbol, value) _Static_assert((symbol) == (value), #symbol " differs on pinned S31")
#define SUBSYSTEM_GATES (HP_SYS_CLKRST_REG_TRACE_CPU_CLK_EN_M | HP_SYS_CLKRST_REG_TRACE_SYS_CLK_EN_M)
#define CLOCK_UNSAFE (HP_SYS_CLKRST_REG_TRACE_CPU_CLK_FORCE_ON_M | \
                      HP_SYS_CLKRST_REG_TRACE_SYS_CLK_FORCE_ON_M | \
                      HP_SYS_CLKRST_REG_TRACE0_RST_EN_M | HP_SYS_CLKRST_REG_TRACE1_RST_EN_M | \
                      HP_SYS_CLKRST_REG_TRACE0_FORCE_NORST_M | HP_SYS_CLKRST_REG_TRACE1_FORCE_NORST_M)

CHECK(HP_SYS_CLKRST_TRACE_CTRL0_REG, 0x20587024u);
CHECK(HP_SYS_CLKRST_REG_TRACE_CPU_CLK_EN_M, 0x01u);
CHECK(HP_SYS_CLKRST_REG_TRACE_SYS_CLK_EN_M, 0x02u);
CHECK(CLOCK_UNSAFE, 0xfcu);
CHECK(DR_REG_TRACE_BASE, 0x2d000000u);
CHECK(TRACE_CLK_EN_M, 0x01u);
CHECK(TRACE_FIFO_EMPTY_M, 0x01u);
CHECK(TRACE_WORK_STATUS_M, 0x06u);
CHECK(TRACE_FIFO_OVERFLOW_INTR_RAW_M, 0x01u);
CHECK(TRACE_MEM_FULL_INTR_RAW_M, 0x02u);
CHECK(TRACE_TRIGGER_ON_M, 0x01u);
CHECK(TRACE_TRIGGER_OFF_M, 0x02u);
CHECK(TRACE_MEM_LOOP_M, 0x04u);
CHECK(TRACE_RESTART_ENA_M, 0x08u);
CHECK(TRACE_MEM_CURRENT_ADDR_UPDATE_M, 0x01u);
CHECK(TRACE_DM_TRIGGER_ENA_M, 0x01u);
CHECK(TRACE_RESET_ENA_M, 0x02u);
CHECK(TRACE_HALT_ENA_M, 0x04u);
CHECK(TRACE_STALL_ENA_M, 0x08u);
CHECK(TRACE_FULL_ADDRESS_M, 0x10u);
CHECK(TRACE_IMPLICIT_EXCEPT_M, 0x20u);
CHECK(TRACE_FILTER_EN_M, 0x01u);
CHECK(TRACE_MATCH_COMP_M, 0x02u);
CHECK(TRACE_P_INPUT_M, 0x01u);
CHECK(TRACE_P_FUNCTION_M, 0x1cu);
CHECK(TRACE_P_NOTIFY_M, 0x20u);
CHECK(TRACE_MATCH_MODE_M, 0x30000u);
CHECK(TRACE_P_MATCH_M, UINT32_MAX);
CHECK(TRACE_RESYNC_MODE_M, 0x3000000u);

extern void d86b_match(void);
extern void d86b_decoy(void);

__asm__(
    ".pushsection .text.d86b_probe,\"ax\",@progbits\n"
    ".option push\n"
    ".option norvc\n"
    ".balign 4\n"
    ".global d86b_match\n"
    ".type d86b_match,@function\n"
    "d86b_match:\n"
    "addi zero,zero,0\n"
    "jalr zero,0(ra)\n"
    ".size d86b_match,.-d86b_match\n"
    ".global d86b_decoy\n"
    ".type d86b_decoy,@function\n"
    "d86b_decoy:\n"
    "addi zero,zero,0\n"
    "jalr zero,0(ra)\n"
    ".size d86b_decoy,.-d86b_decoy\n"
    ".option pop\n"
    ".popsection\n");

enum { CAPACITY = 256 };
#define LEFT_GUARD UINT32_C(0x71d86b01)
#define RIGHT_GUARD UINT32_C(0x71d86b02)

static volatile struct {
    uint32_t left[4];
    uint8_t bytes[CAPACITY];
    uint32_t right[4];
} arena __attribute__((aligned(16)));

_Static_assert(offsetof(__typeof__(arena), bytes) == 16, "left guard layout");
_Static_assert(offsetof(__typeof__(arena), right) == 16 + CAPACITY, "right guard layout");

static unsigned guards_ok(void)
{
    for (size_t i = 0; i < 4; ++i) {
        if (arena.left[i] != LEFT_GUARD || arena.right[i] != RIGHT_GUARD) {
            return 0;
        }
    }
    return 1;
}

void app_main(void)
{
    unsigned core = esp_cpu_get_core_id();
    if (core != 0) {
        printf("D86B ABORT reason=wrong_core\n");
        return;
    }

    uint32_t clocks = REG_READ(HP_SYS_CLKRST_TRACE_CTRL0_REG);
    const char *reason = "ownership_unproven";
    if (clocks & ~SUBSYSTEM_GATES) {
        reason = "clock_control_unsafe";
    } else if ((clocks & SUBSYSTEM_GATES) != SUBSYSTEM_GATES) {
        reason = "clock_enable_unproven";
    }

    /* Comparing the object address with the documented aperture is only a
       placement check. The object itself supplies every RAM access. */
    uintptr_t base = (uintptr_t)&arena;
    unsigned tcm = base >= UINT32_C(0x2f000000) &&
                   base <= UINT32_C(0x2f080000) - sizeof(arena);
    for (size_t i = 0; i < 4; ++i) {
        arena.left[i] = LEFT_GUARD;
        arena.right[i] = RIGHT_GUARD;
    }
    printf("D86B PC match=%08" PRIxPTR " decoy=%08" PRIxPTR " core=%u tcm=%u\n",
           (uintptr_t)d86b_match, (uintptr_t)d86b_decoy, core, tcm);
    printf("D86B PRE clk=%08" PRIx32 " guards=%u\n", clocks, guards_ok());

    /* No TRACE0 register access follows a failed ownership precondition. */
    uint32_t post = REG_READ(HP_SYS_CLKRST_TRACE_CTRL0_REG);
    printf("D86B POST clk=%08" PRIx32 " guards=%u\n", post, guards_ok());
    printf("D86B ABORT reason=%s\n", post == clocks ? reason : "clock_changed");
}
