/* D86D alternative app_main for the pinned D68 project. Cold-boot TRACE0 range-filter check. */
#include <stdbool.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#include "sdkconfig.h"
#include "esp_cpu.h"
#include "esp_rom_sys.h"
#include "soc/hp_peri0_pms_reg.h"
#include "soc/hp_peri1_pms_reg.h"
#include "soc/hp_sys_clkrst_reg.h"
#include "soc/trace_reg.h"

#if !CONFIG_IDF_TARGET_ESP32S31 || !CONFIG_ESP_MAIN_TASK_AFFINITY_CPU0 || !CONFIG_ESP_CONSOLE_UART
#error "D86D requires the S31 CPU0-pinned main task and UART console"
#endif

#if CONFIG_SECURE_ENABLE_TEE || CONFIG_ESP_RISCV_TRACE_ENABLE || CONFIG_PM_ENABLE || \
    CONFIG_ESP_SYSTEM_GDBSTUB_RUNTIME
#error "D86D requires direct trusted-domain access and exclusive TRACE ownership"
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
CHECK(RESET_REASON_CHIP_POWER_ON, 1);
CHECK(DR_REG_TRACE1_BASE, 0x2d001000u);
CHECK(HP_PERI0_PMS_READ_TEE_TRACE0_M | HP_PERI0_PMS_WRITE_TEE_TRACE0_M, 0x11u);
CHECK(HP_PERI0_PMS_READ_TEE_TRACE1_M, 0x01u);
CHECK(HP_PERI1_PMS_READ_TEE_HP_CLKRST_M | HP_PERI1_PMS_WRITE_TEE_HP_CLKRST_M, 0x11u);
CHECK(DR_REG_TRACE_BASE, 0x2d000000u);
CHECK(TRACE_CLK_EN_M, 0x01u);
CHECK(TRACE_FIFO_EMPTY_M, 0x01u);
CHECK(TRACE_WORK_STATUS_M, 0x06u);
CHECK(TRACE_FIFO_OVERFLOW_INTR_RAW_M, 0x01u);
CHECK(TRACE_MEM_FULL_INTR_RAW_M, 0x02u);
CHECK(TRACE_TRIGGER_REG, 0x2d000020u);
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
CHECK(TRACE_MEM_START_ADDR_M, UINT32_MAX);
CHECK(TRACE_MEM_END_ADDR_M, UINT32_MAX);
CHECK(TRACE_MEM_CURRENT_ADDR_M, UINT32_MAX);
CHECK(TRACE_FIFO_OVERFLOW_INTR_ENA_M | TRACE_MEM_FULL_INTR_ENA_M, 3u);
CHECK(TRACE_RESYNC_MODE_M, 0x3000000u);

CHECK(TRACE_FILTER_CONTROL_REG, 0x2d000028u);
CHECK(TRACE_FILTER_COMPARATOR_CONTROL_REG, 0x2d000030u);
CHECK(TRACE_FILTER_P_COMPARATOR_MATCH_REG, 0x2d000034u);
CHECK(TRACE_FILTER_S_COMPARATOR_MATCH_REG, 0x2d000038u);
CHECK(TRACE_MATCH_COMP_M, 0x02u);
CHECK(TRACE_P_INPUT_M, 0x00001u);
CHECK(TRACE_P_FUNCTION_M, 0x0001cu);
CHECK(TRACE_P_NOTIFY_M, 0x00020u);
CHECK(TRACE_S_INPUT_M, 0x00100u);
CHECK(TRACE_S_FUNCTION_M, 0x01c00u);
CHECK(TRACE_S_NOTIFY_M, 0x02000u);
CHECK(TRACE_MATCH_MODE_M, 0x30000u);
CHECK(TRACE_P_MATCH_M, UINT32_MAX);
CHECK(TRACE_S_MATCH_M, UINT32_MAX);

/* P >= lower and S <= upper, both iaddr, with notifications disabled. */
#define RANGE_COMPARE ((5u << TRACE_P_FUNCTION_S) | (3u << TRACE_S_FUNCTION_S) | \
                       (1u << TRACE_MATCH_MODE_S))
#define RANGE_FILTER (TRACE_MATCH_COMP_M | TRACE_FILTER_EN_M)
CHECK(RANGE_COMPARE, 0x00010c14u);
CHECK(RANGE_FILTER, 0x03u);

extern void d86d_probe(uintptr_t trigger, uint32_t on, uint32_t off);
extern const char d86d_window_begin[], d86d_window_end[], d86d_off_pc[];
extern const char d86d_range_first[], d86d_range_last[];

/* RV32 ABI: a0 = TRIGGER, a1 = ON, a2 = OFF. Both stores leave
   loop/restart clear. Keep the labels on individual 32-bit instructions. */
__asm__(
    ".pushsection .text.d86d_probe,\"ax\",@progbits\n"
    ".option push\n"
    ".option norvc\n"
    ".option norelax\n"
    ".balign 4\n"
    ".global d86d_probe,d86d_on_pc,d86d_window_begin,d86d_window_end,d86d_off_pc\n"
    ".global d86d_range_first,d86d_range_last\n"
    ".type d86d_probe,@function\n"
    "d86d_probe:\n"
    "d86d_on_pc:\n"
    "sw a1,0(a0)\n"
    "d86d_window_begin:\n"
    "fence iorw,iorw\n"
    "addi zero,zero,0\n"
    "d86d_range_first:\n"
    "addi zero,zero,0\n"
    "addi zero,zero,0\n"
    "d86d_range_last:\n"
    "addi zero,zero,0\n"
    "d86d_window_end:\n"
    "d86d_off_pc:\n"
    "sw a2,0(a0)\n"
    "fence iorw,iorw\n"
    "jalr zero,0(ra)\n"
    ".size d86d_probe,.-d86d_probe\n"
    ".option pop\n"
    ".popsection\n");

/* The programmed endpoint lies inside the object. Leave 64 bytes of
   owned RAM past it, even if the endpoint itself is written. */
enum { CAPACITY = 256, END_OFFSET = 192, DRAIN_POLLS = 4096 };
#define FILL UINT8_C(0xa5)
#define LEFT_GUARD UINT32_C(0x71d86d01)
#define RIGHT_GUARD UINT32_C(0x71d86d02)

static volatile struct {
    uint32_t left[4];
    uint8_t bytes[CAPACITY];
    uint32_t right[4];
} arena __attribute__((aligned(16)));

_Static_assert(offsetof(__typeof__(arena), bytes) == 16, "left guard layout");
_Static_assert(offsetof(__typeof__(arena), right) == 16 + CAPACITY, "right guard layout");

static uint32_t claimed;

static unsigned guards_ok(void)
{
    for (size_t i = 0; i < 4; ++i) {
        if (arena.left[i] != LEFT_GUARD || arena.right[i] != RIGHT_GUARD) {
            return 0;
        }
    }
    return 1;
}

/* Each line is a raw register snapshot in this order. The same offsets
   apply to both instances, but writes below use TRACE0 register names only. */
#define SNAPSHOT_FIELDS(X) \
    X(local, TRACE_CLOCK_GATE_REG) \
    X(start, TRACE_MEM_START_ADDR_REG) \
    X(end, TRACE_MEM_END_ADDR_REG) \
    X(cursor, TRACE_MEM_CURRENT_ADDR_REG) \
    X(trigger, TRACE_TRIGGER_REG) \
    X(config, TRACE_CONFIG_REG) \
    X(filter, TRACE_FILTER_CONTROL_REG) \
    X(match_control, TRACE_FILTER_MATCH_CONTROL_REG) \
    X(compare, TRACE_FILTER_COMPARATOR_CONTROL_REG) \
    X(primary, TRACE_FILTER_P_COMPARATOR_MATCH_REG) \
    X(secondary, TRACE_FILTER_S_COMPARATOR_MATCH_REG) \
    X(resync, TRACE_RESYNC_PROLONGED_REG) \
    X(ahb, TRACE_AHB_CONFIG_REG) \
    X(intr, TRACE_INTR_ENA_REG) \
    X(fifo, TRACE_FIFO_STATUS_REG) \
    X(raw, TRACE_INTR_RAW_REG) \
    X(date, TRACE_DATE_REG)

#define FIELD(name, reg) uint32_t name;
struct snapshot { SNAPSHOT_FIELDS(FIELD) };
#undef FIELD

static const struct snapshot reset_state = {
    .local = TRACE_CLK_EN_M,
    .end = UINT32_MAX,
    .trigger = TRACE_MEM_LOOP_M | TRACE_RESTART_ENA_M,
    .resync = 0x80,
    .fifo = TRACE_FIFO_EMPTY_M,
    .date = 36733584,
};

static void fence_io(void)
{
    __asm__ volatile ("fence iorw, iorw" ::: "memory");
}

static uint32_t root(void)
{
    return REG_READ(HP_SYS_CLKRST_TRACE_CTRL0_REG);
}

static bool snapshot(uint32_t base, struct snapshot *state)
{
    if (root() != SUBSYSTEM_GATES) {
        return false;
    }
    uint32_t offset = base - DR_REG_TRACE0_BASE;
    /* With subsystem gates on, read the local gate first. */
    if (REG_READ(TRACE_CLOCK_GATE_REG + offset) != TRACE_CLK_EN_M) {
        return false;
    }
#define READ(name, reg) state->name = REG_READ((reg) + offset);
    SNAPSHOT_FIELDS(READ)
#undef READ
    return state->local == TRACE_CLK_EN_M && root() == SUBSYSTEM_GATES;
}

static bool same(const struct snapshot *a, const struct snapshot *b)
{
#define SAME(name, reg) && a->name == b->name
    return true SNAPSHOT_FIELDS(SAME);
#undef SAME
}

static void emit(const char *kind, const struct snapshot *state)
{
    printf("D86D %s", kind);
#define PRINT(name, reg) printf(" " #name "=%08" PRIx32, state->name);
    SNAPSHOT_FIELDS(PRINT)
#undef PRINT
    printf(" guards=%u\n", guards_ok());
}

static bool can_gate_after_refusal(void)
{
    struct snapshot t0, t1;
    return snapshot(DR_REG_TRACE0_BASE, &t0) && snapshot(DR_REG_TRACE1_BASE, &t1) &&
           t0.fifo == TRACE_FIFO_EMPTY_M && t1.fifo == TRACE_FIFO_EMPTY_M &&
           t0.raw == 0 && t1.raw == 0;
}

static bool restore_root(void)
{
    if (root() != SUBSYSTEM_GATES) {
        return false;
    }
    REG_WRITE(HP_SYS_CLKRST_TRACE_CTRL0_REG, 0);
    fence_io();
    return root() == 0;
}

static bool permissions_ok(void)
{
    const uint32_t clock_rw = HP_PERI1_PMS_READ_TEE_HP_CLKRST_M |
                              HP_PERI1_PMS_WRITE_TEE_HP_CLKRST_M;
    const uint32_t trace0_rw = HP_PERI0_PMS_READ_TEE_TRACE0_M |
                               HP_PERI0_PMS_WRITE_TEE_TRACE0_M;
    return (REG_READ(HP_PERI1_PMS_HP_CLKRST_CTRL_REG) & clock_rw) == clock_rw &&
           (REG_READ(HP_PERI0_PMS_TRACE0_CTRL_REG) & trace0_rw) == trace0_rw &&
           (REG_READ(HP_PERI0_PMS_TRACE1_CTRL_REG) & HP_PERI0_PMS_READ_TEE_TRACE1_M);
}

static void abort_marker(const char *why)
{
    printf("D86D ABORT reason=%s\n", why);
}

void app_main(void)
{
    const unsigned core = esp_cpu_get_core_id();
    const unsigned reset = esp_rom_get_reset_reason(0);
    const uintptr_t base = (uintptr_t)&arena;
    const uintptr_t start = (uintptr_t)&arena.bytes[0];
    const uintptr_t on = (uintptr_t)d86d_probe;
    const uintptr_t begin = (uintptr_t)d86d_window_begin;
    const uintptr_t end = (uintptr_t)d86d_window_end;
    const uintptr_t first = (uintptr_t)d86d_range_first;
    const uintptr_t last = (uintptr_t)d86d_range_last;
    const uintptr_t off = (uintptr_t)d86d_off_pc;

    if (core != 0 || reset != RESET_REASON_CHIP_POWER_ON) {
        abort_marker("core_or_reset");
        return;
    }
    if (base < UINT32_C(0x2f000000) || base > UINT32_C(0x2f080000) - sizeof(arena) ||
        (start & 15u) || !on || ((on | begin | off) & 3u) ||
        begin <= on || begin - on != 4 || off <= begin || off - begin != 20 ||
        end != off || first != begin + 8 || last != end - 4) {
        abort_marker("arena_or_pc");
        return;
    }
    if (__atomic_exchange_n(&claimed, 1, __ATOMIC_ACQ_REL)) {
        abort_marker("already_claimed");
        return;
    }
    if (!permissions_ok() || root() != 0) {
        abort_marker("permission_or_root");
        return;
    }

    for (size_t i = 0; i < 4; ++i) {
        arena.left[i] = LEFT_GUARD;
        arena.right[i] = RIGHT_GUARD;
    }
    for (size_t i = 0; i < CAPACITY; ++i) {
        arena.bytes[i] = FILL;
    }
    fence_io();
    if (!guards_ok() || root() != 0) {
        abort_marker("guard_or_root");
        return;
    }

    REG_WRITE(HP_SYS_CLKRST_TRACE_CTRL0_REG, SUBSYSTEM_GATES);
    fence_io();
    const uint32_t armed_root = root();
    struct snapshot pre, t1pre, armed, stopped, post, t1post;
    if (armed_root != SUBSYSTEM_GATES ||
        !snapshot(DR_REG_TRACE0_BASE, &pre) || !snapshot(DR_REG_TRACE1_BASE, &t1pre) ||
        !same(&pre, &reset_state) || !same(&t1pre, &reset_state)) {
        if (can_gate_after_refusal()) {
            (void)restore_root();
        }
        abort_marker("trace_precondition");
        return;
    }

    /* The reset snapshot proves FILTER_EN is clear. Program byte PCs. */
    REG_WRITE(TRACE_TRIGGER_REG, 0);
    REG_WRITE(TRACE_CONFIG_REG, TRACE_FULL_ADDRESS_M);
    REG_WRITE(TRACE_MEM_START_ADDR_REG, start);
    REG_WRITE(TRACE_MEM_END_ADDR_REG, start + END_OFFSET);
    REG_WRITE(TRACE_MEM_ADDR_UPDATE_REG, TRACE_MEM_CURRENT_ADDR_UPDATE_M);
    fence_io();

    REG_WRITE(TRACE_FILTER_P_COMPARATOR_MATCH_REG, first);
    REG_WRITE(TRACE_FILTER_S_COMPARATOR_MATCH_REG, last);
    REG_WRITE(TRACE_FILTER_COMPARATOR_CONTROL_REG, RANGE_COMPARE);
    fence_io();
    REG_WRITE(TRACE_FILTER_CONTROL_REG, TRACE_MATCH_COMP_M);
    fence_io();
    REG_WRITE(TRACE_FILTER_CONTROL_REG, RANGE_FILTER);
    fence_io();

    struct snapshot expected = pre;
    expected.start = expected.cursor = start;
    expected.end = start + END_OFFSET;
    expected.trigger = 0;
    expected.config = TRACE_FULL_ADDRESS_M;
    expected.filter = RANGE_FILTER;
    expected.compare = RANGE_COMPARE;
    expected.primary = first;
    expected.secondary = last;

    const bool ready = snapshot(DR_REG_TRACE0_BASE, &armed) && same(&armed, &expected) &&
                       guards_ok();
    if (ready) {
        /* Restart is already proven clear. Recheck the root before ON. */
        if (root() != SUBSYSTEM_GATES) {
            abort_marker("root_changed");
            return;
        }
        d86d_probe(TRACE_TRIGGER_REG, TRACE_TRIGGER_ON_M, TRACE_TRIGGER_OFF_M);
    }

    bool drained = false;
    for (unsigned i = 0; i < DRAIN_POLLS; ++i) {
        if (root() != SUBSYSTEM_GATES ||
            REG_READ(TRACE_CLOCK_GATE_REG) != TRACE_CLK_EN_M) {
            break;
        }
        uint32_t fifo = REG_READ(TRACE_FIFO_STATUS_REG);
        if (REG_READ(TRACE_INTR_RAW_REG) != 0 || (fifo & TRACE_WORK_STATUS_M) >=
            (2u << TRACE_WORK_STATUS_S)) {
            break;
        }
        if (fifo == TRACE_FIFO_EMPTY_M) {
            drained = true;
            break;
        }
    }
    fence_io();
    if (!drained || !snapshot(DR_REG_TRACE0_BASE, &stopped) ||
        stopped.fifo != TRACE_FIFO_EMPTY_M || stopped.raw != 0 ||
        !snapshot(DR_REG_TRACE1_BASE, &t1post) || !same(&t1pre, &t1post)) {
        /* Leave clocks and the static destination in place on uncertain drain. */
        abort_marker("drain_or_trace1");
        return;
    }

    bool valid = ready && stopped.cursor > start && stopped.cursor < start + END_OFFSET &&
                 guards_ok();
    struct snapshot expected_stop = expected;
    expected_stop.cursor = stopped.cursor;
    valid = valid && same(&stopped, &expected_stop);
    const size_t count = valid ? stopped.cursor - start : 0;
    for (size_t i = count; valid && i < CAPACITY; ++i) {
        valid = arena.bytes[i] == FILL;
    }
    fence_io();
    struct snapshot stable;
    if (!snapshot(DR_REG_TRACE0_BASE, &stable) || !same(&stopped, &stable)) {
        abort_marker("unstable_stop");
        return;
    }
    /* Restore only fields touched above and reload the saved (START) cursor.
       Never echo the trigger action bits. */
    REG_WRITE(TRACE_FILTER_CONTROL_REG, pre.filter);
    fence_io();
    REG_WRITE(TRACE_FILTER_COMPARATOR_CONTROL_REG, pre.compare);
    REG_WRITE(TRACE_FILTER_P_COMPARATOR_MATCH_REG, pre.primary);
    REG_WRITE(TRACE_FILTER_S_COMPARATOR_MATCH_REG, pre.secondary);
    REG_WRITE(TRACE_CONFIG_REG, pre.config);
    REG_WRITE(TRACE_MEM_END_ADDR_REG, pre.end);
    REG_WRITE(TRACE_MEM_START_ADDR_REG, pre.start);
    REG_WRITE(TRACE_MEM_ADDR_UPDATE_REG, TRACE_MEM_CURRENT_ADDR_UPDATE_M);
    REG_WRITE(TRACE_TRIGGER_REG, pre.trigger);
    fence_io();
    if (!snapshot(DR_REG_TRACE0_BASE, &post) || !same(&pre, &post) ||
        !snapshot(DR_REG_TRACE1_BASE, &t1post) || !same(&t1pre, &t1post)) {
        abort_marker("restore_readback");
        return;
    }
    const bool restored = restore_root();
    if (!valid || !restored || !guards_ok()) {
        abort_marker("capture_or_restore");
        return;
    }

    printf("D86D PC on=%08" PRIxPTR " off=%08" PRIxPTR
           " begin=%08" PRIxPTR " end=%08" PRIxPTR
           " first=%08" PRIxPTR " last=%08" PRIxPTR " core=%u tcm=1\n",
           on, off, begin, end, first, last, core);
    printf("D86D CLOCK original=00000000 armed=%08" PRIx32
           " restored=00000000 reset=%u\n", armed_root, reset);
    emit("PRE", &pre);
    emit("T1PRE", &t1pre);
    emit("ARMED", &armed);
    emit("STOP", &stopped);
    emit("POST", &post);
    emit("T1POST", &t1post);
    printf("D86D DATA n=%u hex=", (unsigned)count);
    for (size_t i = 0; i < count; ++i) {
        printf("%02x", (unsigned)arena.bytes[i]);
    }
    printf("\nD86D END result=capture\n");
}
