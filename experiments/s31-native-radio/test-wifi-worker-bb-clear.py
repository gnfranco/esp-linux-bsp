#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract exact worker ioctl logic; simulated MMIO, never RF."""
import pathlib
import subprocess
import sys
import tempfile

root=pathlib.Path(sys.argv[1])
source=(root/"drivers/soc/esp32s31-wifi-irq.c").read_text()
runtime=(root/"drivers/soc/esp32s31-wifi-runtime.h").read_text()
snapshot_ms=runtime[runtime.index("#define S31_RUNTIME_DWELL_MS"):runtime.index("/*\n * Offline PREPARED")]
uapi=(root/"include/uapi/linux/esp32s31-phy-worker.h").read_text()
fn=source[source.index("static const u32 s31_fe_states[]"):source.index("static int s31_runtime_clock_arm(")]+source[source.index("static long s31_worker_ioctl("):source.index("static const struct file_operations s31_worker_fops")]
mac_clock_defs=source[source.index("#define S31_MAC_RX_CLK1"):source.index("struct s31_prepared_bench {")]
prepared_clk1=source[source.index("#define S31_LPCON_WIFI_LP_CLK_CONF"):source.index("/* Observations only.")]
ana_defs=source[source.index("#define S31_ANA_DATE"):source.index("static bool s31_ana_idle(")]
ana_enum=source[source.rindex("enum s31_ana_observed {",0,source.index("S31_ANA_OBS_DATE,")):source.index("static bool s31_prepared_ana_samples_match(")]
ana_sample=source[source.index("static bool s31_prepared_ana_samples_match("):source.index("/*\n * The control windows")]
ana_reference=source[source.index("static bool s31_runtime_bbpll_result("):source.index("static bool s31_runtime_ana_step(")]
dt_defs=source[source.index("#define S31_RUNTIME_NEGATIVE_DT"):source.index("/* Read-only fields from ESP32-S31")]
profile=source[source.index("static int s31_check_profile("):source.index("/* Optional experimental diagnostic;")]
register_start=source.index("static int s31_worker_register(")
register=source[register_start:source.index("\n}",register_start)+2]
freq_ana_enum=source[source.index("enum s31_freq_ana_state {"):source.index("struct s31_prepared_bench {")]
prefix=r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define __user
#define __iomem
#define noinline __attribute__((noinline))
typedef uint8_t u8;
typedef uint32_t u32;
typedef uint16_t u16;
typedef int32_t s32;
typedef int16_t s16;
typedef uint64_t u64;
typedef long long s64;
#define U32_MAX UINT32_MAX
#define ARRAY_SIZE(x) (sizeof(x)/sizeof((x)[0]))
#define READ_ONCE(x) (x)
#define clamp(v, lo, hi) min(max(v, lo), hi)
#define FIELD_GET(mask, v) (((v) & (mask)) >> __builtin_ctz(mask))
#define BIT(n) (1u<<(n))
#define S31_MODEM_CLK_CONF1 0x14
#define S31_MODEM_RST_CONF 0x10
#define S31_LP_XTAL_MHZ 127u
#define S31_LP_TSENS_CTRL 0x030
#define S31_LP_AON_SAR2_PWDET 0x068
#define S31_PMU_CLK_STATE0 0x1c8
#define GENMASK(h,l) ((UINT32_MAX << (l)) & (UINT32_MAX >> (31-(h))))
#define container_of(ptr, type, member) ((type *)((char *)(ptr) - offsetof(type, member)))
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define max_t(type, a, b) ((type)(a) > (type)(b) ? (type)(a) : (type)(b))
#define msecs_to_jiffies(ms) (ms)
#define lockdep_assert_held(m) assert(*(m))
#define CAP_SYS_RAWIO 17
#define SYSTEM_RUNNING 1
#define S31_CAL_PREPARED 1
#define S31_CAL_QUARANTINED 2
enum {
    GROUP_OK, GROUP_INITIAL_SHORT, GROUP_MID_SHORT, GROUP_PRESTORE_SHORT,
    GROUP_CONFIG, GROUP_BB, GROUP_BUSY, GROUP_WRONG=GROUP_BUSY+8,
    GROUP_SIBLING=GROUP_WRONG+8, GROUP_DROP=GROUP_SIBLING+8,
    GROUP_GRANT=GROUP_DROP+21, GROUP_DEADLINE=GROUP_GRANT+21,
    GROUP_CASE_COUNT=GROUP_DEADLINE+21
};
enum {
    SW_OK, SW_SHORT, SW_PRECHECK, SW_DROP, SW_WRONG=SW_DROP+8,
    SW_SIBLING=SW_WRONG+8, SW_HW=SW_SIBLING+8, SW_GRANT=SW_HW+8,
    SW_BUSY0=SW_GRANT+8, SW_BUSY1=SW_BUSY0+8, SW_BURST=SW_BUSY1+8,
    SW_LOCAL=SW_BURST+8, SW_GLOBAL=SW_LOCAL+8, SW_POWER=SW_GLOBAL+8,
    SW_CLOCK=SW_POWER+8, SW_BB=SW_CLOCK+8, SW_CASE_COUNT=SW_BB+8
};
enum {
    REG4_OK, REG4_STATUS_CHANGED, REG4_STATUS_VARIATION, REG4_NO_TIMING, REG4_SHORT_LEASE, REG4_SHORT_GROUP, REG4_EXTENDED,
    REG4_INCONSISTENT, REG4_HEALTH, REG4_LATCH, REG4_RESTORE, REG4_PRECHECK,
    REG4_ECHO, REG4_BUSY=REG4_ECHO+2, REG4_GRANT=REG4_BUSY+2,
    REG4_SESSION=REG4_GRANT+2, REG4_LOCAL=REG4_SESSION+2,
    REG4_CONTEXT=REG4_LOCAL+2, REG4_CASE_COUNT=REG4_CONTEXT+2
};
static unsigned reg4_case, reg4_reads, reg4_logs;
enum {
    POWERED_OK, POWERED_CHANGED, POWERED_NO_STATUS, POWERED_NO_TIMING,
    POWERED_SHORT_LEASE, POWERED_SHORT_PHASE, POWERED_NO_SW, POWERED_INCONSISTENT,
    POWERED_FINAL_HEALTH, POWERED_RF_OFF, POWERED_BIAS,
    POWERED_BUSY, POWERED_ECHO=POWERED_BUSY+2,
    POWERED_DROP=POWERED_ECHO+2, POWERED_TIMING=POWERED_DROP+4,
    POWERED_GRANT=POWERED_TIMING+6, POWERED_LOCAL=POWERED_GRANT+6,
    POWERED_SESSION=POWERED_LOCAL+6, POWERED_SDM=POWERED_SESSION+6,
    POWERED_PBUS=POWERED_SDM+6, POWERED_SW=POWERED_PBUS+6,
    POWERED_CASE_COUNT=POWERED_SW+6
};
static unsigned powered_case, powered_step, powered_logs;
static u32 powered_result;
enum {
    ADC_OK, ADC_MASK, ADC_BASELINE, ADC_FINAL_HEALTH, ADC_FINAL_READ,
    ADC_DROP, ADC_BAD_SECOND=ADC_DROP+4, ADC_GRANT=ADC_BAD_SECOND+4,
    ADC_LOCAL=ADC_GRANT+4, ADC_LEASE=ADC_LOCAL+4, ADC_DRIFT=ADC_LEASE+4,
    ADC_PRE_GRANT=ADC_DRIFT+4, ADC_PRE_LOCAL=ADC_PRE_GRANT+4,
    ADC_PRE_DRIFT=ADC_PRE_LOCAL+4, ADC_CASE_COUNT=ADC_PRE_DRIFT+4
};
static unsigned adc_case, adc_stores, adc_reads, adc_logs;
enum {
    MASTER_OK, MASTER_LATCH, MASTER_BASE, MASTER_FREQ, MASTER_TXRX,
    MASTER_FIRST_READ, MASTER_FIRST_SECOND_READ, MASTER_SECOND_READ,
    MASTER_SECOND_SECOND_READ, MASTER_DROP_SECOND, MASTER_GRANT_FIRST,
    MASTER_GRANT_SECOND, MASTER_TIME_FIRST, MASTER_TIME_SECOND,
    MASTER_ADC_FIRST, MASTER_ROUTE_SECOND, MASTER_CASE_COUNT
};
static unsigned master_case, master_stores, master_reads, master_logs;
enum {
    INVENTORY_OFF, INVENTORY_OK, INVENTORY_DRIFT,
    INVENTORY_ENTRY_GRANT, INVENTORY_ENTRY_CLOCK, INVENTORY_ENTRY_TXRX,
    INVENTORY_MID_GRANT, INVENTORY_MID_CLOCK, INVENTORY_MID_TXRX,
    INVENTORY_MID_FREQ, INVENTORY_MID_LEASE, INVENTORY_MID_DEADLINE,
    INVENTORY_EXIT_GRANT, INVENTORY_EXIT_CLOCK, INVENTORY_EXIT_TXRX,
    INVENTORY_EXIT_FREQ, INVENTORY_EXIT_LEASE, INVENTORY_EXIT_DEADLINE,
    INVENTORY_CASE_COUNT
};
static unsigned inventory_case, inventory_passes, inventory_logs, inventory_next;
static void inventory_fault(unsigned fault);

enum {
    PARTIAL_OFF, PARTIAL_OK, PARTIAL_SHORT,
    PARTIAL_BASE, PARTIAL_ECHO=PARTIAL_BASE+12,
    PARTIAL_SECOND=PARTIAL_ECHO+13, PARTIAL_GRANT=PARTIAL_SECOND+14,
    PARTIAL_LOCAL=PARTIAL_GRANT+14, PARTIAL_LEASE=PARTIAL_LOCAL+14,
    PARTIAL_PBUS=PARTIAL_LEASE+14, PARTIAL_FREQ=PARTIAL_PBUS+14,
    PARTIAL_TXRX=PARTIAL_FREQ+14, PARTIAL_CASE_COUNT=PARTIAL_TXRX+14
};
enum { ANALOG_OK=1, ANALOG_NO_MAP, ANALOG_FE_DRIFT, ANALOG_CLK_DRIFT, ANALOG_AON_DRIFT,
       ANALOG_AON_ERROR, ANALOG_GRANT, ANALOG_DEADLINE, ANALOG_LEASE, ANALOG_CASE_COUNT };
enum {
    TSENS_OK=1, TSENS_NOOP, TSENS_BASELINE, TSENS_SELECTOR, TSENS_ROUTE,
    TSENS_WRONG_WRITE, TSENS_DROPPED_DATA, TSENS_BAD_READBACK,
    TSENS_DROP, TSENS_BUSY=TSENS_DROP+3, TSENS_GRANT=TSENS_BUSY+3,
    TSENS_DRIFT=TSENS_GRANT+3, TSENS_PHASE=TSENS_DRIFT+3,
    TSENS_LEASE, TSENS_CASE_COUNT
};
#define MEASURE_BANK_READS (3+4+5+5+8*5)
enum {
    MEASURE_BASELINE=1, MEASURE_STABLE, MEASURE_RAW_CHANGE, MEASURE_READY_HIGH,
    MEASURE_READY_BASELINE, MEASURE_EXTREME, MEASURE_MIXED_EXTREME,
    MEASURE_ONE_QUALIFIED, MEASURE_MASK_CLEAR, MEASURE_OTHER_WAKE_CONFIG,
    MEASURE_HART, MEASURE_POWERED, MEASURE_READ_DRIFT, MEASURE_WAKE_ACTIVE,
    MEASURE_SAMPLE_ACTIVE, MEASURE_RATE_DRIFT, MEASURE_MASK_DRIFT, MEASURE_LP_DRIFT,
    MEASURE_LATCH, MEASURE_LEASE, MEASURE_DEADLINE,
    MEASURE_DROP, MEASURE_GRANT=MEASURE_DROP+6,
    MEASURE_PRE_READ=MEASURE_GRANT+6, MEASURE_POST_READ=MEASURE_PRE_READ+8,
    MEASURE_BANK_GRANT=MEASURE_POST_READ+8,
    MEASURE_CASE_COUNT=MEASURE_BANK_GRANT+MEASURE_BANK_READS
};
enum {
    RC_OK=1, RC_PRESET, RC_TSENS_INCONCLUSIVE, RC_NO_OWNER, RC_SELECTOR_DROP,
    RC_STALE, RC_ECHO, RC_READBACK, RC_BUSY, RC_SELECTOR_DRIFT, RC_ROUTE_DRIFT,
    RC_SIBLING_DRIFT, RC_HART_LOSS, RC_TSENS_DRIFT, RC_GRANT_LOSS, RC_CMD_LATE,
    RC_LEASE_SHORT, RC_CASE_COUNT
};
static unsigned rc_case, rc_commands, rc_logs;
static bool rc_busy, rc_waited, rc_hart_lost;
static unsigned char rc_regs[21], rc_gate;
enum {
    FILTER_ALL_CODES=64, FILTER_MATCH=FILTER_ALL_CODES, FILTER_MIXED,
    FILTER_READBACK, FILTER_ECHO, FILTER_STALE, FILTER_CMD_LATE, FILTER_PHASE_LATE,
    FILTER_GRANT, FILTER_ROUTE, FILTER_SELECTOR, FILTER_SIBLING, FILTER_HART,
    FILTER_TSENS, FILTER_RESTORE, FILTER_SHORT, FILTER_INCONCLUSIVE, FILTER_CASE_COUNT
};
static const u8 filter_order[]={20,21,22,23,24,25,28,29,30,31,4,5,6,7,12,13,14,15};
static unsigned filter_case, filter_code, filter_commands, filter_expected_count;
static unsigned filter_selects, filter_logs, filter_changed;
static bool filter_busy;
static u8 filter_values[18], filter_bank[32];
static u32 filter_sequence[54];

static void setup_filter(unsigned scenario)
{
    int x=56+(scenario<46 ? scenario : 50);
    int p0=min(40,max(2,82*x/200-8)), p1=min(20,max(2,82*x/400-8));
    int p2=min(30,max(0,820*x/3744-8)), p3=min(20,max(0,820*x/4160-8));
    int p5=min(20,max(0,820*x/3328-8));
    u8 values[]={min(60,p2+6),min(60,p2+6),max(2,p2-2),p2,p3,p3,
                 p5,p5,p5+64,p5,p0,p0,p1,p1,p0,p0,p1,p1};

    filter_case=scenario;
    filter_code=scenario<FILTER_ALL_CODES ? scenario : 55;
    rc_regs[20]=0x80 | filter_code;
    memcpy(filter_values,values,sizeof(values));
    for (unsigned i=0;i<ARRAY_SIZE(filter_order);i++) {
        unsigned reg=filter_order[i];
        u32 read=(reg<<8) | 0x67;
        bool match=scenario==FILTER_MATCH || (scenario==FILTER_MIXED && i%2);

        filter_bank[reg]=match ? values[i] : values[i]^0xff;
        filter_sequence[filter_expected_count++]=read;
        if (!match) {
            filter_sequence[filter_expected_count++]=BIT(24) | ((u32)values[i]<<16) | read;
            filter_sequence[filter_expected_count++]=read;
            ++filter_changed;
        }
    }
}

enum {
    RFPLL_ALL_CODES=32, RFPLL_HIGH=RFPLL_ALL_CODES, RFPLL_HIGH_EDGE, RFPLL_LAST,
    RFPLL_TIMEOUT, RFPLL_STALE, RFPLL_INIT_READBACK, RFPLL_FINAL_READBACK,
    RFPLL_ROUTE_DRIFT, RFPLL_SELECTOR_DRIFT, RFPLL_SIBLING_DRIFT, RFPLL_GRANT,
    RFPLL_OWNER, RFPLL_TSENS, RFPLL_HART, RFPLL_CMD_LATE, RFPLL_PHASE_LATE,
    RFPLL_RESTORE, RFPLL_ENDPOINT, RFPLL_SHORT, RFPLL_FILTER_FAIL, RFPLL_ANA_DRIFT, RFPLL_CASE_COUNT
};
static const u8 rfpll_derived[]={9,10,11,12,13,14,16,17,18,19,20,21,23,24,25,26,
                                27,28,30,31,31,31,31,31,31,31,31,31,31,31,31,31};
static unsigned rfpll_case, rfpll_commands, rfpll_expected, rfpll_selects, rfpll_logs;
static unsigned rfpll_polls, rfpll_observed, rfpll_code, rfpll_poll_start;
static u32 rfpll_sequence[87];
static u8 rfpll_status[32], rfpll_init[6], rfpll_saved, rfpll_baseline, rfpll_final;
static u8 rfpll_bank[22];
static bool rfpll_busy, rfpll_waited;

enum {
    FREQ_EDGE, FREQ_STALE_DONE, FREQ_SAMPLED_EDGE, FREQ_TIMEOUT, FREQ_PHASE_LATE,
    FREQ_STALE_BUS, FREQ_READBACK, FREQ_ROUTE, FREQ_BUSY_LATE, FREQ_FINAL_SDM,
    FREQ_XTAL, FREQ_ENDPOINT, FREQ_SHORT, FREQ_CHGP_FAIL,
    FREQ_ANA_CLEAR, FREQ_ANA_BEFORE, FREQ_ANA_LATE, FREQ_ANA_SKIPPED,
    FREQ_ANA_OTHER_BIT, FREQ_ANA_LOW24, FREQ_ANA_SPLIT, FREQ_ANA_BAD_ECHO,
    FREQ_ANA_WRONG_BYTE, FREQ_ANA_STALE_BYTE, FREQ_ANA_REASSERT,
    FREQ_ANA_RESOURCE_LOSS, FREQ_PAIRED, FREQ_HIGH_CLEARS,
    FREQ_SET_SKIPPED, FREQ_SET_WRONG_WRITE, FREQ_SET_STALE_WRITE, FREQ_SET_BAD_ECHO,
    FREQ_SET_WRONG_BYTE, FREQ_SET_STALE_BYTE, FREQ_SET_RESOURCE_LOSS, FREQ_SET_LEASE_LOSS,
    FREQ_SET_EARLY, FREQ_SET_OTHER_BIT, FREQ_SET_LOW24, FREQ_SET_SPLIT, FREQ_SET_CHATTER,
    FREQ_SET_LATE, FREQ_SET_OFF_STAGE, FREQ_SET_READ_ECHO, FREQ_SET_READ_LEASE,
    FREQ_SET_ROUTE, FREQ_SET_SELECTOR, FREQ_SET_SIBLING, FREQ_FINAL_RESERVE, FREQ_CASE_COUNT,
    CAP_HIGH=FREQ_CASE_COUNT, CAP_LOW, CAP_BAD_READ, CAP_GRANT, CAP_DEADLINE,
    CAP_TSENS_FF, CAP_TSENS_BUS, CAP_LEGACY_80, CAP_CASE_END
};
static unsigned freq_case, freq_logs, freq_commands, freq_selects, freq_polls, freq_waits;
static bool freq_busy;
static unsigned cap_logs;
enum { POST_NONE, POST_OK, POST_BAD_RAM, POST_GUARD, POST_BAD_FE, POST_CASE_END };
static unsigned post_case, post_writes, post_reads, post_fe_writes, post_logs;
enum { SAR2_NONE, SAR2_PROGRAM, SAR2_SKIP, SAR2_BAD_CODE, SAR2_BAD_INIT,
       SAR2_XTAL_GRANT, SAR2_SIBLING, SAR2_BAD_ROUTE, SAR2_CASE_END };
static unsigned sar2_case, sar2_commands, sar2_selects, sar2_logs;
static u8 sar2_code, sar2_init;

static bool sar2_success(void)
{
    return sar2_case==SAR2_PROGRAM || sar2_case==SAR2_SKIP;
}

static u32 post_ram[45], post_fe[2];
enum { RX_NONE, RX_OK, RX_DATA_READBACK, RX_CTRL_READBACK, RX_GRANT,
       RX_DEADLINE, RX_FE_GUARD, RX_BB_READBACK, RX_PULSE, RX_SAR2_FAIL, RX_CASE_END };
static unsigned rx_case, rx_stores, rx_logs;
enum { ACTIVE_NONE, ACTIVE_OK, ACTIVE_ALREADY_ENABLED, ACTIVE_CLOCK_READBACK,
       ACTIVE_PULSE_READBACK, ACTIVE_TX_DRIFT, ACTIVE_GRANT, ACTIVE_LEASE,
       ACTIVE_PHASE, ACTIVE_RESTORE_READBACK, ACTIVE_CASE_END };
static unsigned active_case, active_stores, active_logs;
static unsigned active_coverage, analog_rx_coverage;
enum { RX_ANALOG_NONE, RX_ANALOG_OK, RX_ANALOG_BUSY, RX_ANALOG_SIBLING,
       RX_ANALOG_INVERSE, RX_ANALOG_LATE, RX_ANALOG_SKIP_NOISE,
       RX_ANALOG_NOISE_READBACK, RX_ANALOG_END };
static unsigned analog_rx_case, analog_rx_stores, analog_rx_logs, analog_rx_raw, analog_rx_busy, analog_rx_noise_logs;
static u32 rx_noise[2];
static u32 rx_agc[0x140/4], rx_bb[0x78/4], rx_bb_a4, rx_fe;
static unsigned freq_refusal_writes, freq_ana_fault_logs, freq_ana_samples, freq_edge_logs;
static u8 freq_rf[16], freq_sdm[7], freq_status[32];

#define FREQ_STORE(addr, byte) (0x1000000 | ((byte) << 16) | (addr)), (addr)
static const u32 freq_program[] = {
    0x0b62, FREQ_STORE(0x0b62, 0x04),
    0x0262, FREQ_STORE(0x0262, 0xc0),
    0x0f62, 0x0262, FREQ_STORE(0x0262, 0xff),
    0x0063, FREQ_STORE(0x0063, 0xa0),
    0x0363, FREQ_STORE(0x0363, 0x31),
    0x0463,
    0x0563, FREQ_STORE(0x0563, 0xbb),
    0x0663, FREQ_STORE(0x0663, 0xe5),
    0x0063, FREQ_STORE(0x0063, 0xa8),
    0x0762, 0x0062, FREQ_STORE(0x0062, 0x28),
    0x0f62, 0x0062, FREQ_STORE(0x0062, 0x08),
    0x0f62, 0x0062, FREQ_STORE(0x0062, 0x28),
    0x0f62, 0x0062, FREQ_STORE(0x0062, 0x68),
};
static const u32 freq_program_ch7[] = {
    0x0b62, FREQ_STORE(0x0b62, 0x04),
    0x0262, FREQ_STORE(0x0262, 0xc0),
    0x0f62, 0x0262, FREQ_STORE(0x0262, 0xff),
    0x0063, FREQ_STORE(0x0063, 0xa0),
    0x0363, FREQ_STORE(0x0363, 0x31),
    0x0463, FREQ_STORE(0x0463, 0x66),
    0x0563, FREQ_STORE(0x0563, 0x66),
    0x0663, FREQ_STORE(0x0663, 0xe3),
    0x0063, FREQ_STORE(0x0063, 0xa8),
    0x0762, 0x0062, FREQ_STORE(0x0062, 0x28),
    0x0f62, 0x0062, FREQ_STORE(0x0062, 0x08),
    0x0f62, 0x0062, FREQ_STORE(0x0062, 0x28),
    0x0f62, 0x0062, FREQ_STORE(0x0062, 0x68),
};
#undef FREQ_STORE
#define FREQ_PROGRAM_COUNT (p.worker_rfpll_ch7 ? ARRAY_SIZE(freq_program_ch7) : ARRAY_SIZE(freq_program))
#define FREQ_CLEAR_INDEX (FREQ_PROGRAM_COUNT-10)
#define FREQ_SET_INDEX (FREQ_PROGRAM_COUNT-2)
static const u32 freq_final[] = {0x0363, 0x0463, 0x0563, 0x0663, 0x0562, 0x0762, 0x0c62};

static bool cap_sampled(void)
{
    return freq_case>=CAP_HIGH && freq_case<=CAP_DEADLINE;
}

static bool freq_success(void)
{
    return freq_case<=FREQ_SAMPLED_EDGE || freq_case==FREQ_ANA_CLEAR ||
           freq_case==FREQ_PAIRED || freq_case==CAP_HIGH || freq_case==CAP_LOW;
}

static bool freq_clears(void)
{
    return freq_case==FREQ_ANA_CLEAR || freq_case==FREQ_ANA_REASSERT ||
           freq_case==FREQ_ANA_WRONG_BYTE || freq_case==FREQ_ANA_STALE_BYTE ||
           freq_case==FREQ_PAIRED ||
           (freq_case>=FREQ_SET_SKIPPED && freq_case<=FREQ_SET_SIBLING);
}

static u8 freq_baseline(void)
{
    return freq_case==FREQ_STALE_DONE || freq_case==FREQ_SAMPLED_EDGE || freq_case==CAP_HIGH ? 0x86 : 0x84;
}

static void rfpll_expect_store(unsigned reg, u8 value)
{
    u32 read=(reg<<8) | 0x62;

    rfpll_sequence[rfpll_expected++]=0x1000000 | ((u32)value<<16) | read;
    rfpll_sequence[rfpll_expected++]=read;
}

static void setup_rfpll(unsigned scenario)
{
    const unsigned regs[]={0,4,15,11,21,13};
    const u8 init[]={0x68,0xa8,scenario%2 ? 0xf3 : 0x30,0x44,0x08,0x0a};
    unsigned samples=scenario==RFPLL_TIMEOUT || scenario==RFPLL_LAST ? 32 :
        scenario<RFPLL_ALL_CODES || scenario==RFPLL_HIGH_EDGE ? 2 : 1;

    rfpll_case=scenario;
    rfpll_code=scenario<RFPLL_ALL_CODES ? scenario : 23;
    rfpll_baseline=scenario==RFPLL_HIGH || scenario==RFPLL_HIGH_EDGE ?
        0x80 | rfpll_code : 0x1c;
    rfpll_saved=rfpll_bank[15]=init[2];
    rfpll_final=(rfpll_saved&0x80) | 0x60 | rfpll_derived[rfpll_code];
    memcpy(rfpll_init,init,sizeof(init));
    rfpll_sequence[rfpll_expected++]=0x0f62;
    for (unsigned i=0;i<ARRAY_SIZE(regs);i++)
        rfpll_expect_store(regs[i],init[i]);
    rfpll_sequence[rfpll_expected++]=0x0e62;
    rfpll_expect_store(15,rfpll_saved&0xbf);
    rfpll_expect_store(15,rfpll_saved&0x9f);
    rfpll_expect_store(15,(rfpll_saved&0x9f)|0x20);
    rfpll_poll_start=rfpll_expected;
    rfpll_polls=samples;
    for (unsigned i=0;i<samples;i++) {
        if (i)
            rfpll_sequence[rfpll_expected++]=0x0f62;
        rfpll_sequence[rfpll_expected++]=0x0e62;
        rfpll_status[i]=i%32;
    }
    if (scenario!=RFPLL_TIMEOUT) {
        rfpll_status[samples-1]=0x80 | rfpll_code;
        rfpll_expect_store(15,rfpll_saved|0x60);
        rfpll_expect_store(15,rfpll_final);
    }
    assert(rfpll_expected<=ARRAY_SIZE(rfpll_sequence));
}

static unsigned measure_case, measure_stores, measure_reads, measure_logs;
static unsigned measure_sleeps, measure_samples, measure_bank_reads;
static u32 measure_bank[0x2c/4];
#define measure_ctrl measure_bank[0]
#define measure_int measure_bank[0x10/4]
#define measure_clk measure_bank[0x18/4]
#define measure_wake measure_bank[0x24/4]
#define measure_rate measure_bank[0x28/4]
static unsigned tsens_case, tsens_setup, tsens_commands, tsens_logs;
static u32 tsens_data;
static bool tsens_busy;
static unsigned analog_case, analog_reads, analog_logs;
static u32 aon, lp_peri[(S31_LP_TSENS_CTRL+4)/4];
#define model_tsens_clk lp_peri[S31_LP_TSENS_CTRL/4]
static unsigned partial_case, partial_stores, partial_logs, partial_passes;
static const unsigned inventory_offsets[]={
    0x808,0x810,0x814,0x818,0x408,0x40c,0x420,0x438,0x444,0x448,0x86c,0x894,
};
static const u32 partial_entry[]={
    0x00184008,0x07072700,0x004f1757,0x5a8,0xc0000000,3,0,0,
    0x100,0x16100003,0x26240c02,0,
};
static const unsigned partial_offsets[]={
    0x810,0x814,0x808,0x818,0x808,0x894,0x408,0x408,0x444,0x408,0x40c,0x444,0x86c,
};
static const u32 partial_values[]={
    0x0f0f0fff,0x00ff0f64,0x00184508,0xaaaa,0x00284508,0x00100000,
    0xc2000000,0xc6000000,0,0xa0000000,7,0,0x26240c04,
};

static const u32 adc_words[]={0x16100000,0x16100002,0x16100003,0x16100002,0x16100000};
static u64 now, now_us;

static unsigned sw_case, sw_stores;
static const unsigned sw_offsets[]={0x24,0x24,0x28,0x28,0x24,0x24,0x28,0x28};
static const u32 sw_words[]={0x82,0x84,0x82,0x84,0x44,0x42,0x44,0x42};
static unsigned group_case, group_logs, group_store_checks[21];
static const u32 group_store_words[]={
    0x3bf87fff,0x5ffa0001,
    0x5ffac00b,0x5ffac009,0x5ffac00f,0x5ffac00d,
    0x5ffb400b,0x5ffb4009,0x5ffb400f,0x5ffb400d,
    0x5ffb000f,0x5ffb000d,0x5ffb000b,0x5ffb0009,
    0x5ffa800f,0x5ffa800d,0x5ffa800b,0x5ffa8009,
    0x5ffa8008,0x3ff87fff,0x5ffa0000
};
static const u32 group_targets[][2]={
    {0x100,0}, {0x100,0x00020000}, {0x100,0x04020000}, {0x100,0x04020100},
    {0x100,0x04020000}, {0x100,0x00020000}, {0x100,0}, {0,0}
};
static const unsigned group_target_word[]={0,1,1,1,1,1,1,0};

static void mock_dev_info(const char *fmt, ...);
static void mock_dev_err(const char *fmt, ...);
#define dev_info(dev, ...) ((void)(dev), mock_dev_info(__VA_ARGS__))
#define dev_err(dev, ...) mock_dev_err(__VA_ARGS__)
#include "esp32s31-wifi-rx-dma.h"
""" + snapshot_ms + r"""
typedef u32 dma_addr_t;
#define DMA_BIT_MASK(bits) ((1ULL << (bits)) - 1)
#define GFP_KERNEL 0
#define dev_is_dma_coherent(dev) false
#define get_dma_ops(dev) NULL
#define device_iommu_mapped(dev) false
struct device { struct device_node *of_node; };
static bool of_property_present(const struct device_node *np,const char *key);
static struct platform_device { struct device dev; } dma_pdev;
static struct platform_device *s31_owner_bound=&dma_pdev;
static volatile u64 dma_translation;
static u64 dma_to_phys(void *dev, dma_addr_t addr)
{
    assert(dev==&dma_pdev.dev);
    return addr + dma_translation;
}

static unsigned dma_allocs, dma_frees;
enum {
    MAC_NONE, MAC_OK, MAC_DROP, MAC_MISMATCH, MAC_BAD_CTRL, MAC_RELOAD,
    MAC_BAD_BASE, MAC_GUARD, MAC_GRANT, MAC_RESTORE, MAC_ALL_ONES, MAC_CLAIM,
    MAC_DISABLE_DROP, MAC_DISABLE_MISMATCH, MAC_WINDOW_READBACK,
    MAC_WINDOW_RESTORE, MAC_BAD_WINDOW, MAC_MAP,
    MAC_D51_OK, MAC_D51_WINDOW, MAC_D51_OTHER_DMA, MAC_D51_UNSTABLE,
    MAC_D51_EXTRA_BITS, MAC_D51_RESTORE, MAC_D51_GUARD, MAC_EXACT_WINDOW,
    MAC_END
};
static unsigned mac_case, mac_claims, mac_maps, mac_reads, mac_stores, mac_coverage, mac_logs;
#define MAC_ORIGINAL_CTRL 0x8005b000u
#define MAC_DISABLED_CTRL 0x0005b000u
#define MAC_D93_ACTIVE_CTRL 0x8805b000u
#define MAC_ORIGINAL_BASE 0x00800000u
#define MAC_DMA_BASE 0x2f034000u
#define MAC_D51_BASE 0x00034000u
#define MAC_OTHER_DMA_DELTA 0x1000u
static u32 mac_dma_handle(void)
{
    if (mac_case==MAC_D51_OTHER_DMA)
        return MAC_DMA_BASE + MAC_OTHER_DMA_DELTA;
    return mac_case ? MAC_DMA_BASE : S31_RX_DMA_POOL_START;
}

static bool mac_dma_pinned(void)
{
    switch (mac_case) {
    case MAC_GRANT: case MAC_RESTORE: case MAC_DROP: case MAC_MISMATCH:
    case MAC_WINDOW_RESTORE:
    case MAC_D51_WINDOW: case MAC_D51_OTHER_DMA: case MAC_D51_UNSTABLE:
    case MAC_D51_EXTRA_BITS: case MAC_D51_RESTORE: case MAC_D51_GUARD:
    case MAC_EXACT_WINDOW:
        return true;
    default:
        return false;
    }
}
static const u32 mac_baseline[] = {
    MAC_ORIGINAL_CTRL, MAC_ORIGINAL_BASE, 0, 0, 0x0007ffff, 0, 0x2f000000, 0
};
static u32 mac_regs[ARRAY_SIZE(mac_baseline)];
typedef unsigned long resource_size_t;
static const unsigned mac_starts[] = { 0x20104080, 0x20104c68, 0x20104c48 };
static const unsigned mac_sizes[] = { 16, 12, 4 };
static const unsigned mac_indices[] = { 0, 4, 7 };
static const unsigned policy_addrs[] = {
    0x201040d8, 0x201040dc, 0x201040e0, 0x201040e4, 0x20104c40,
};
static const unsigned tx_addrs[] = {
    0x20104d70, 0x20104d60, 0x20104d50, 0x20104d40, 0x20104d30,
    0x20104c00, 0x20104cac,
};
static const unsigned response_addrs[] = {
    0x20104004, 0x2010400c, 0x20104014, 0x20104060, 0x20104068, 0x20104070, 0x20104ca0,
};
enum {
    POLICY_NONE, POLICY_OK, POLICY_UNSTABLE, POLICY_ONES, POLICY_CLAIM, POLICY_MAP,
    POLICY_RX_ENABLED, POLICY_LOCAL, POLICY_LEASE, POLICY_GUARD,
    POLICY_END=POLICY_GUARD+2*ARRAY_SIZE(policy_addrs)+1,
    TX_BLOCKED=POLICY_GUARD+2*ARRAY_SIZE(tx_addrs)+1, TX_END,
    RESPONSE_BLOCKED_TX=POLICY_GUARD+2*ARRAY_SIZE(response_addrs)+1,
    RESPONSE_BLOCKED_POLICY, RESPONSE_GRANT, RESPONSE_EXPIRED, RESPONSE_END
};
enum {
    CLOCK_OK=1, CLOCK_BLOCKED, CLOCK_BASELINE, CLOCK_CAC,
    CLOCK_CAC_STATIC, CLOCK_CAC_REBOUND, CLOCK_CAC_UNSTABLE,
    CLOCK_DROP, CLOCK_SECOND=CLOCK_DROP+3, CLOCK_GRANT=CLOCK_SECOND+3,
    CLOCK_LEASE=CLOCK_GRANT+3, CLOCK_LOCAL=CLOCK_LEASE+3,
    CLOCK_DRIFT=CLOCK_LOCAL+3, CLOCK_PRE=CLOCK_DRIFT+3, CLOCK_SURVEY=CLOCK_PRE+4, CLOCK_SURVEY_UNSTABLE, CLOCK_SURVEY_ONES,
    CLOCK_SURVEY_GRANT, CLOCK_SURVEY_CLAIM, CLOCK_SURVEY_MAP, CLOCK_SURVEY_CAC, CLOCK_END
};
enum {
    BASE_EXACT=1, BASE_LOW, BASE_SURVEY, BASE_WINDOW, BASE_EVENT, BASE_INITIAL,
    BASE_FORWARD_BAD, BASE_FORWARD_UNSTABLE, BASE_FORWARD_WINDOW, BASE_FORWARD_STATUS,
    BASE_INVERSE_BAD, BASE_STAGE3_BAD,
    BASE_DESC_PRE, BASE_DESC_FORWARD, BASE_DESC_BEFORE_INVERSE, BASE_DESC_INVERSE,
    BASE_GRANT_PRE, BASE_GRANT_FORWARD, BASE_GRANT_BEFORE_INVERSE, BASE_GRANT_INVERSE,
    BASE_TIME_PRE, BASE_TIME_FORWARD, BASE_TIME_BEFORE_INVERSE, BASE_TIME_INVERSE,
    BASE_END
};
static unsigned base_case, base_stores, base_store_logs, base_rmbs, base_wmbs;
static u64 base_coverage, joint_coverage;
static bool ch7_coverage;
enum {
    JOINT_OK=1, JOINT_ENTRY, JOINT_CTRL, JOINT_BASE, JOINT_CLOCK, JOINT_QUEUE,
    JOINT_PA, JOINT_TX_CLOCK, JOINT_AGC, JOINT_EXPIRE, JOINT_LEASE,
    JOINT_DROP, JOINT_STORES=35, JOINT_END=JOINT_DROP+JOINT_STORES
};
static unsigned joint_case, joint_stores, joint_raw, joint_checks, joint_summary;
static unsigned joint_event_reads;
enum {
    STATE_OK=1, STATE_CLAIM, STATE_MAP=STATE_CLAIM+6, STATE_FAULT=STATE_MAP+6,
    STATE_UNSTABLE=0, STATE_ONES, STATE_GRANT, STATE_DEADLINE, STATE_GUARD,
    STATE_FAULTS, STATE_END=STATE_FAULT+4*STATE_FAULTS
};
static const u32 state_addrs[]={
    0x20104e30, 0x20104e34, 0x201043bc, 0x201043b8, 0x201043b4, 0x20104cb4,
};
static const char *const state_stages[]={"entry","active-first","active-second","final"};
static u32 state_regs[ARRAY_SIZE(state_addrs)];
static unsigned state_case, state_claims, state_maps, state_reads, state_logs,
                state_summary, state_event_reads;
static bool state_stopped;
static u64 state_coverage;
enum {
    RELOAD_OK=1, RELOAD_CLAIM_FIRST, RELOAD_CLAIM_LAST, RELOAD_MAP_FIRST, RELOAD_MAP_LAST,
    RELOAD_FORMAT, RELOAD_CSI, RELOAD_UNSTABLE, RELOAD_ONES, RELOAD_BEFORE,
    RELOAD_WINDOW_BAD, RELOAD_SIZE_BAD, RELOAD_BASE_BAD, RELOAD_GRANT, RELOAD_DEADLINE,
    RELOAD_STUCK, RELOAD_CTRL_DRIFT, RELOAD_QUEUE_DRIFT, RELOAD_RAW_ONES,
    RELOAD_RAW_UNSTABLE, RELOAD_DESC_DRIFT, RELOAD_FE_DRIFT,
    RELOAD_PREP_OK, RELOAD_PREP_BASELINE, RELOAD_PREP_CSI, RELOAD_PREP_UNSTABLE,
    RELOAD_PREP_BEFORE, RELOAD_PREP_DROP, RELOAD_PREP_DRIFT, RELOAD_PREP_PAIR,
    RELOAD_PREP_GRANT, RELOAD_PREP_DEADLINE, RELOAD_END,
};
static const u32 reload_addrs[]={0x2010407c,0x20104098};
static const u32 reload_store_addrs[]={0x20104c68,0x20104c6c,0x20104084,0x20104080};
static u32 reload_regs[2];
static unsigned reload_case, reload_claims, reload_maps, reload_format_reads,
                reload_stores, reload_store_logs, reload_word_logs, reload_summary,
                reload_ctrl_reads, reload_raw_reads, reload_rmbs, reload_wmbs;
static u64 reload_coverage;
enum {
    ENABLE_OK=1, ENABLE_NO_RELOAD, ENABLE_PRE_CTRL, ENABLE_DROP, ENABLE_DROP_INVERSE,
    ENABLE_RESERVED, ENABLE_CURSOR_ONES, ENABLE_CURSOR_UNSTABLE,
    ENABLE_DESC_BEFORE, ENABLE_DESC_ACTIVE, ENABLE_DESC_AFTER,
    ENABLE_GRANT, ENABLE_DEADLINE, ENABLE_FE, ENABLE_QUEUE, ENABLE_FORMAT,
    ENABLE_LEASE_SPLIT, ENABLE_END,
};
static const char *const enable_stages[]={"before","active","after"};
static const u32 enable_addrs[]={0x20104080,0x20104088,0x2010408c,0x20104c48};
static const struct {
    unsigned stores, verified, checkpoints, words;
    const char *stage;
} enable_results[ENABLE_END]={
    [ENABLE_OK]={2,2,3,12,"complete"},
    [ENABLE_NO_RELOAD]={0,0,0,0,"d62.1"},
    [ENABLE_PRE_CTRL]={0,0,0,0,"before"},
    [ENABLE_DROP]={1,0,1,4,"active"},
    [ENABLE_DROP_INVERSE]={2,1,2,8,"after"},
    [ENABLE_RESERVED]={1,0,1,4,"active"},
    [ENABLE_CURSOR_ONES]={1,0,1,4,"active"},
    [ENABLE_CURSOR_UNSTABLE]={1,0,1,6,"active"},
    [ENABLE_DESC_BEFORE]={0,0,0,4,"before"},
    [ENABLE_DESC_ACTIVE]={1,0,1,8,"active"},
    [ENABLE_DESC_AFTER]={2,1,2,12,"after"},
    [ENABLE_GRANT]={1,0,1,4,"active"},
    [ENABLE_DEADLINE]={1,0,1,4,"active"},
    [ENABLE_FE]={1,0,1,4,"active"},
    [ENABLE_QUEUE]={1,0,1,4,"active"},
    [ENABLE_FORMAT]={1,0,1,4,"active"},
    [ENABLE_LEASE_SPLIT]={2,2,3,12,"complete"},
};
static unsigned enable_case, enable_stores, enable_store_logs, enable_words,
                enable_summary, enable_wmbs, enable_rmbs, enable_cursor_reads,
                enable_post_reload_reads;
static bool enable_started;
static u64 enable_coverage;
static bool enable_success(void) { return enable_case==ENABLE_OK || enable_case==ENABLE_LEASE_SPLIT; }
enum {
    ISO_OK=1, ISO_CLAIM_FIRST, ISO_CLAIM_LAST, ISO_MAP_FIRST, ISO_MAP_LAST,
    ISO_ONES, ISO_UNSTABLE, ISO_ACTIVE_DRIFT, ISO_AFTER_DRIFT, ISO_GRANT,
    ISO_DEADLINE, ISO_LATE_OK, ISO_DESC_AFTER, ISO_END,
};
static const u32 iso_addrs[]={
    0x201040d8,0x201040dc,0x201040e0,0x20104104,0x20104114,0x20104118,
    0x20104c80,0x20104c8c,0x20104c98,0x20104cbc,0x20104e04,
};
static u32 iso_regs[ARRAY_SIZE(iso_addrs)];
enum {
    WIN_OK=1, WIN_WRITEBACK, WIN_GATE_ALREADY_ENABLED, WIN_D64_FAULT, WIN_PRE_DESC, WIN_PRE_TX, WIN_PRE_FORMAT,
    WIN_PRE_GRANT, WIN_PRE_TIME, WIN_POST_GRANT, WIN_POST_TIME, WIN_INVERSE_GRANT,
    WIN_INVERSE_TIME, WIN_FE, WIN_TX, WIN_FORMAT, WIN_TX_CLOCK, WIN_PA,
    WIN_UNSTABLE_CURSOR, WIN_UNSTABLE_DESC, WIN_UNSTABLE_DATA, WIN_BAD_BUF,
    WIN_BAD_NEXT, WIN_BAD_SIZE, WIN_BAD_LENGTH, WIN_DISABLE_FAULT,
    REL_OK, REL_D64_FAULT, REL_PRE_GRANT, REL_PRE_TIME, REL_DROP,
    REL_POST_GRANT, REL_POST_TIME, REL_ENABLE_DROP, REL_DISABLE_DROP,
    REL_TX_FIELD, REL_TX_CLOCK, REL_PA, REL_TX_INVENTORY, REL_DAC_CLOCK,
    REL_DISABLE_GRANT, REL_DISABLE_TIME, REL_RESTORE_GRANT, REL_RESTORE_TIME,
    REL_RESTORE_DROP, REL_RESTORE_POST_GRANT, REL_RESTORE_POST_TIME, WIN_END,
};
static unsigned window_case, window_analog, window_stores, window_logs, window_wmbs;
static unsigned window_reads, window_hold, window_summary, window_raw;
static u64 window_coverage;
enum d75_case {
    D75_OK=1, D75_DROP_SET, D75_SPLIT_SET, D75_OWNER, D75_TX,
    D75_DROP_ENABLE, D75_DROP_DISABLE, D75_DROP_RESTORE, D75_END,
    D75_PARTIAL_ENABLE,
};
static unsigned d75_case, d75_bb_stores, d75_lp_stores, d75_timg_reads, d75_mpdu_reads;
enum {
    D78_OK=1, D78_MPDU_CLAIM, D78_MPDU_MAP, D78_BRX_CLAIM, D78_BRX_MAP,
    D78_MPDU_CUTOFF, D78_BRX_CUTOFF, D78_MPDU_ONES, D78_BRX_ONES, D78_PREPIN, D78_END,
};
static unsigned d78_case, d78_reads, d78_logs;
static unsigned d92_stores;
enum { D93_OK, D93_DROP_ENABLE, D93_DROP_DISABLE, D93_LEGACY_ENABLE, D93_BEACON_ONLY, D93_END };
static unsigned d93_case;
static bool d78_claimed, d78_mapped;
static u32 d78_brx;
static bool d75_saw_split;
static bool d75_mpdu_claimed, d75_mpdu_mapped;
static u32 d75_timg[64], d75_access_words[]={3, 0x11, 0x11}, d75_mpdu;
static unsigned release_logs, release_stores, release_verified;
enum {
    SNIFF_OK=1, SNIFF_RAW, SNIFF_DROP, SNIFF_SECOND=SNIFF_DROP+6,
    SNIFF_PRE_GRANT=SNIFF_SECOND+6, SNIFF_POST_TX=SNIFF_PRE_GRANT+6,
    SNIFF_DESC=SNIFF_POST_TX+6, SNIFF_TIME, SNIFF_END,
};
static const u32 sniffer_words[]={0x1e7c0,0x3e7c0,0x3e6c0,0x3e440,0x3e6c0,0x3e7c0,0x1e7c0};
static unsigned sniffer_case, sniffer_logs, sniffer_stores, sniffer_verified, sniffer_reads;
static u64 sniffer_coverage;
static bool window_raw_candidate(void)
{
    return window_case==WIN_WRITEBACK || sniffer_case==SNIFF_RAW;
}
static bool release_case(void) { return window_case>=REL_OK; }
static bool window_skipped(void) { return window_case==WIN_D64_FAULT || window_case==REL_D64_FAULT; }
static bool window_success(void)
{
    if (sniffer_case)
        return sniffer_case<=SNIFF_RAW;
    return window_case==WIN_OK || window_case==WIN_WRITEBACK ||
           window_case==WIN_GATE_ALREADY_ENABLED || window_case==REL_OK;
}
static bool window_disable_verified(void)
{
    return window_stores==2 && window_case!=WIN_DISABLE_FAULT &&
           window_case!=REL_DISABLE_DROP && window_case!=REL_DISABLE_GRANT &&
           window_case!=REL_DISABLE_TIME;
}
static const struct {
    unsigned ctrl, analog, logs, stores, verified;
    u32 journal;
} release_results[]={
    [REL_OK-REL_OK]={2,JOINT_STORES,2,2,2,0},
    [REL_D64_FAULT-REL_OK]={0,0,0,0,0,0},
    [REL_PRE_GRANT-REL_OK]={0,20,1,0,0,0x4080ca50},
    [REL_PRE_TIME-REL_OK]={0,20,1,0,0,0x4080ca50},
    [REL_DROP-REL_OK]={0,20,1,1,0,0x4080ca50},
    [REL_POST_GRANT-REL_OK]={0,20,1,1,0,0x4080c850},
    [REL_POST_TIME-REL_OK]={0,20,1,1,0,0x4080c850},
    [REL_ENABLE_DROP-REL_OK]={1,20,1,1,1,0x4080c850},
    [REL_DISABLE_DROP-REL_OK]={2,20,1,1,1,0x4080c850},
    [REL_TX_FIELD-REL_OK]={1,20,1,1,1,0x4080c850},
    [REL_TX_CLOCK-REL_OK]={1,20,1,1,1,0x4080c850},
    [REL_PA-REL_OK]={1,20,1,1,1,0x4080c850},
    [REL_TX_INVENTORY-REL_OK]={1,20,1,1,1,0x4080c850},
    [REL_DAC_CLOCK-REL_OK]={1,20,1,1,1,0x4080c850},
    [REL_DISABLE_GRANT-REL_OK]={2,20,1,1,1,0x4080c850},
    [REL_DISABLE_TIME-REL_OK]={2,20,1,1,1,0x4080c850},
    [REL_RESTORE_GRANT-REL_OK]={2,20,2,1,1,0x4080c850},
    [REL_RESTORE_TIME-REL_OK]={2,20,2,1,1,0x4080c850},
    [REL_RESTORE_DROP-REL_OK]={2,20,2,2,1,0x4080c850},
    [REL_RESTORE_POST_GRANT-REL_OK]={2,20,2,2,1,0x4080ca50},
    [REL_RESTORE_POST_TIME-REL_OK]={2,20,2,2,1,0x4080ca50},
};

static unsigned iso_case, iso_claims, iso_maps, iso_reads, iso_words, iso_summary;
static u64 iso_coverage;
static const struct {
    const char *stage, *enable_stage;
    unsigned checkpoints, pairs, reads, words, stores;
} iso_results[ISO_END]={
    [ISO_OK]={"complete","complete",3,33,66,33,2},
    [ISO_CLAIM_FIRST]={"claim","d62.1",0,0,0,0,0},
    [ISO_CLAIM_LAST]={"claim","d62.1",0,0,0,0,0},
    [ISO_MAP_FIRST]={"map","d62.1",0,0,0,0,0},
    [ISO_MAP_LAST]={"map","d62.1",0,0,0,0,0},
    [ISO_ONES]={"before","before",0,3,8,4,0},
    [ISO_UNSTABLE]={"before","before",0,3,8,4,0},
    [ISO_ACTIVE_DRIFT]={"active","active",1,14,30,15,1},
    [ISO_AFTER_DRIFT]={"after","after",2,25,52,26,2},
    [ISO_GRANT]={"before","before",0,3,7,3,0},
    [ISO_DEADLINE]={"before","before",0,3,7,3,0},
    [ISO_LATE_OK]={"complete","complete",3,33,66,33,2},
    [ISO_DESC_AFTER]={"d63","after",3,33,66,33,2},
};
static bool window_active(void)
{
    return window_case && !window_skipped() && iso_summary;
}
static bool iso_success(void) { return iso_case==ISO_OK || iso_case==ISO_LATE_OK; }
static bool iso_preflight_fault(void) { return iso_case>=ISO_CLAIM_FIRST && iso_case<=ISO_MAP_LAST; }

static u32 iso_value(unsigned index, unsigned checkpoint, unsigned pass)
{
    if (index==3) {
        if (iso_case==ISO_ONES)
            return U32_MAX;
        if ((iso_case==ISO_UNSTABLE && pass) ||
            (iso_case==ISO_ACTIVE_DRIFT && checkpoint==1) ||
            (iso_case==ISO_AFTER_DRIFT && checkpoint==2))
            return 0x80123456;
    }
    return 0xa0000000 | index;
}

static unsigned prep_attempts, prep_logs, prep_summary;
static bool reload_prep(void) { return reload_case>=RELOAD_PREP_OK; }
static bool reload_success(void) { return reload_case==RELOAD_OK || reload_case==RELOAD_PREP_OK; }
static bool prep_attempt_expected(void) { return reload_case==RELOAD_PREP_OK || reload_case>=RELOAD_PREP_DROP; }

static bool reload_mapping_fault(void)
{
    return reload_case>=RELOAD_CLAIM_FIRST && reload_case<=RELOAD_MAP_LAST;
}

static bool state_preflight(void)
{
    return (state_case>=STATE_CLAIM && state_case<STATE_FAULT) || reload_mapping_fault() || iso_preflight_fault();
}
static bool joint_success(void)
{
    return joint_case==JOINT_OK && state_case<=STATE_OK;
}
static unsigned state_target(void)
{
    return ((state_case-STATE_FAULT)/STATE_FAULTS*6+2)*2;
}
static unsigned state_fault(void)
{
    return (state_case-STATE_FAULT)%STATE_FAULTS;
}
static u32 state_value(unsigned index)
{
    return 0x12890abc+index;
}
static bool joint_active(void);
static bool base_success(void) { return base_case==BASE_EXACT || base_case==BASE_LOW; }
static unsigned base_expected_stores(void)
{
    switch (base_case) {
    case BASE_EXACT: case BASE_LOW: case BASE_INVERSE_BAD: case BASE_STAGE3_BAD:
    case BASE_DESC_INVERSE: case BASE_GRANT_INVERSE: case BASE_TIME_INVERSE:
        return 2;
    case BASE_FORWARD_BAD: case BASE_FORWARD_UNSTABLE: case BASE_FORWARD_WINDOW:
    case BASE_FORWARD_STATUS: case BASE_DESC_FORWARD: case BASE_DESC_BEFORE_INVERSE:
    case BASE_GRANT_FORWARD: case BASE_GRANT_BEFORE_INVERSE:
    case BASE_TIME_FORWARD: case BASE_TIME_BEFORE_INVERSE:
        return 1;
    default:
        return 0;
    }
}
static const u32 base_survey_expected[]={0,0,0x1e7c0,0,0,0x87800000,0x87800000,0x87800000,0x2f000000};
static unsigned clock_case, clock_stores, clock_claims, clock_maps, clock_store_logs,
                clock_word_logs, clock_summary_logs, clock_reads[5], clock_observed[5][18];
static bool clock_active;
static u64 clock_coverage;
static const u32 clock_sequence[]={0x003be5ff,0x001be5ff,0x001be7ff,0x001be5ff};
static const unsigned survey_addrs[] = {
    0x2010401c, 0x20104078, 0x201040e4, 0x201040a8,
    0x20104c40, 0x201040fc, 0x20104100, 0x20104108, 0x20104c70,
};
static u32 clock_mac_regs[14], survey_regs[ARRAY_SIZE(survey_addrs)-1];
static unsigned survey_reads;
static bool survey_enabled(void) { return clock_case>=CLOCK_SURVEY; }
static unsigned clock_claim_count(void) { return 14+(survey_enabled() ? ARRAY_SIZE(survey_regs) : 0); }
static const u32 clock_mac_expected[]={0,0,0,0,0,0,0xe000,0x80000000,0,0,0x10000,0,0,0};

static unsigned clock_addr(unsigned index)
{
    if (index >= 14)
        return survey_addrs[index-14];
    return index<ARRAY_SIZE(tx_addrs) ? tx_addrs[index] : response_addrs[index-ARRAY_SIZE(tx_addrs)];
}

static unsigned policy_case, policy_reads, policy_ctrl_reads, policy_next;
static unsigned policy_word_logs, policy_summary_logs, policy_coverage;
static bool policy_claimed, policy_mapped, policy_started;
static unsigned tx_case, tx_coverage;
static bool tx_phase, response_phase;
static unsigned response_case, response_coverage;
static u32 policy_reg;
static unsigned snapshot_count(void)
{
    if (response_phase)
        return ARRAY_SIZE(response_addrs);
    return tx_phase ? ARRAY_SIZE(tx_addrs) : ARRAY_SIZE(policy_addrs);
}
static unsigned snapshot_addr(unsigned index)
{
    if (response_phase)
        return response_addrs[index];
    return tx_phase ? tx_addrs[index] : policy_addrs[index];
}
static u32 policy_value(unsigned index)
{
    if (tx_phase)
        return (index % 4) << 30 | index;
    return index == 0 ? 0 : 0x12340000 | index;
}

#define dev_name(dev) ((void)(dev), "wifi")
static bool request_mem_region(resource_size_t start, resource_size_t size, const char *name)
{
    if (d75_case && start==0x2010430c) {
        assert(size==4 && !d75_mpdu_claimed && !d75_mpdu_mapped);
        if (d78_case==D78_MPDU_CLAIM)
            return false;
        d75_mpdu_claimed=true;
        return true;
    }

    if (d78_case && start==0x20104314) {
        assert(size==4 && !d78_claimed && !d78_mapped);
        if (d78_case==D78_BRX_CLAIM)
            return false;
        d78_claimed=true;
        return true;
    }
    assert(mac_case && dma_allocs==1 && !dma_frees);
    if (iso_case && reload_maps==ARRAY_SIZE(reload_addrs)) {
        assert(iso_claims<ARRAY_SIZE(iso_addrs) && iso_claims==iso_maps &&
               start==iso_addrs[iso_claims] && size==4 && !clock_stores);
        for (unsigned i=0;i<ARRAY_SIZE(mac_starts);i++)
            assert(start+size<=mac_starts[i] || start>=mac_starts[i]+mac_sizes[i]);
        for (unsigned i=0;i<clock_claims;i++)
            assert(start!=clock_addr(i));
        for (unsigned i=0;i<state_claims;i++)
            assert(start!=state_addrs[i]);
        for (unsigned i=0;i<reload_claims;i++)
            assert(start!=reload_addrs[i]);
        if ((iso_case==ISO_CLAIM_FIRST && !iso_claims) ||
            (iso_case==ISO_CLAIM_LAST && iso_claims==ARRAY_SIZE(iso_addrs)-1))
            return false;
        ++iso_claims;
        return true;
    }
    if (reload_case && state_claims==ARRAY_SIZE(state_addrs)) {
        assert(reload_claims<ARRAY_SIZE(reload_addrs) && size==4 &&
               start==reload_addrs[reload_claims] && !(start%4) && !clock_stores);
        for (unsigned i=0;i<ARRAY_SIZE(mac_starts);i++)
            assert(start+size<=mac_starts[i] || start>=mac_starts[i]+mac_sizes[i]);
        for (unsigned i=0;i<clock_claims;i++)
            assert(start!=clock_addr(i));
        if (reload_case==RELOAD_CLAIM_FIRST+reload_claims)
            return false;
        ++reload_claims;
        return true;
    }
    if (clock_active && clock_claims==clock_claim_count()) {
        assert(state_case && state_claims<ARRAY_SIZE(state_addrs) && size==4 &&
               start==state_addrs[state_claims] && !(start%4) && !clock_stores);
        for (unsigned i=0;i<ARRAY_SIZE(mac_starts);i++)
            assert(start+size<=mac_starts[i] || start>=mac_starts[i]+mac_sizes[i]);
        for (unsigned i=0;i<clock_claims;i++)
            assert(start!=clock_addr(i));
        if (state_case==STATE_CLAIM+state_claims)
            return false;
        ++state_claims;
        return true;
    }
    if (clock_active) {
        assert(clock_claims<clock_claim_count() && size==4 && start==clock_addr(clock_claims));
        for (unsigned i=0;i<ARRAY_SIZE(mac_starts);i++)
            assert(start+size<=mac_starts[i] || start>=mac_starts[i]+mac_sizes[i]);
        if (clock_case==CLOCK_SURVEY_CLAIM && clock_claims==14)
            return NULL;
        ++clock_claims;
        return true;
    }
    if (mac_logs) {
        assert(policy_case && mac_claims==3 && mac_maps==3 && mac_stores==7);
        assert(!policy_claimed && !policy_mapped && policy_next<snapshot_count());
        assert(start==snapshot_addr(policy_next) && size==sizeof(u32) && !strcmp(name,"wifi"));
        policy_started=true;
        if (policy_case==POLICY_CLAIM && policy_next==1)
            return false;
        policy_claimed=true;
        return true;
    }
    assert(mac_claims<ARRAY_SIZE(mac_starts) && start==mac_starts[mac_claims] &&
           size==mac_sizes[mac_claims] && !strcmp(name,"wifi"));
    if (mac_case==MAC_CLAIM && mac_claims==1)
        return false;
    ++mac_claims;
    return true;
}
static void *ioremap(resource_size_t start, resource_size_t size)
{
    if (d75_case && start==0x2010430c) {
        assert(size==4 && d75_mpdu_claimed && !d75_mpdu_mapped);
        if (d78_case==D78_MPDU_MAP)
            return NULL;
        d75_mpdu_mapped=true;
        return &d75_mpdu;
    }
    if (d78_case && start==0x20104314) {
        assert(size==4 && d78_claimed && !d78_mapped);
        if (d78_case==D78_BRX_MAP)
            return NULL;
        d78_mapped=true;
        return &d78_brx;
    }
    if (iso_case && reload_maps==ARRAY_SIZE(reload_addrs)) {
        assert(iso_claims==iso_maps+1 && start==iso_addrs[iso_maps] &&
               size==4 && !clock_stores);
        if ((iso_case==ISO_MAP_FIRST && !iso_maps) ||
            (iso_case==ISO_MAP_LAST && iso_maps==ARRAY_SIZE(iso_addrs)-1))
            return NULL;
        return &iso_regs[iso_maps++];
    }
    if (reload_case && state_maps==ARRAY_SIZE(state_addrs)) {
        assert(reload_maps<ARRAY_SIZE(reload_addrs) && reload_claims==reload_maps+1 &&
               size==4 && start==reload_addrs[reload_maps] && !clock_stores);
        if (reload_case==RELOAD_MAP_FIRST+reload_maps)
            return NULL;
        return &reload_regs[reload_maps++];
    }
    if (clock_active && clock_maps==clock_claim_count()) {
        assert(state_case && state_claims==state_maps+1 && size==4 &&
               start==state_addrs[state_maps] && !clock_stores);
        if (state_case==STATE_MAP+state_maps)
            return NULL;
        return &state_regs[state_maps++];
    }
    if (clock_active) {
        assert(clock_claims==clock_maps+1 && size==4 && start==clock_addr(clock_maps));
        if (clock_case==CLOCK_SURVEY_MAP && clock_maps==14)
            return NULL;
        if (clock_maps>=14)
            return &survey_regs[clock_maps++-14];
        return &clock_mac_regs[clock_maps++];
    }
    if (policy_claimed) {
        assert(!policy_mapped && start==snapshot_addr(policy_next) && size==sizeof(u32));
        if (policy_case==POLICY_MAP && policy_next==1)
            return NULL;
        policy_mapped=true;
        return &policy_reg;
    }
    assert(mac_claims==mac_maps+1 && start==mac_starts[mac_maps] && size==mac_sizes[mac_maps]);
    if (mac_case==MAC_MAP && mac_maps==1)
        return NULL;
    return &mac_regs[mac_indices[mac_maps++]];
}
static void iounmap(void *addr)
{
    if (d75_case && addr==&d75_mpdu) {
        assert(d75_mpdu_claimed && d75_mpdu_mapped);
        d75_mpdu_mapped=false;
        return;
    }
    if (addr==&d78_brx) {
        assert(d78_claimed && d78_mapped);
        d78_mapped=false;
        return;
    }
    if (iso_maps && addr==&iso_regs[iso_maps-1]) {
        --iso_maps;
        return;
    }
    if (reload_maps && addr==&reload_regs[reload_maps-1]) {
        --reload_maps;
        return;
    }
    if (state_maps && addr==&state_regs[state_maps-1]) {
        --state_maps;
        return;
    }
    if (clock_active && clock_maps &&
        addr==(clock_maps>14 ? &survey_regs[clock_maps-15] : &clock_mac_regs[clock_maps-1])) {
        --clock_maps;
        return;
    }
    if (addr==&policy_reg) {
        assert(policy_claimed && policy_mapped);
        policy_mapped=false;
        return;
    }
    assert(mac_maps && addr==&mac_regs[mac_indices[--mac_maps]]);
}
static void release_mem_region(resource_size_t start, resource_size_t size)
{
    if (d75_case && start==0x2010430c) {
        assert(size==4 && d75_mpdu_claimed && !d75_mpdu_mapped);
        d75_mpdu_claimed=false;
        return;
    }
    if (d78_case && start==0x20104314) {
        assert(size==4 && d78_claimed && !d78_mapped);
        d78_claimed=false;
        return;
    }
    if (iso_claims && start==iso_addrs[iso_claims-1]) {
        assert(size==4 && !clock_stores && iso_claims==iso_maps+1);
        --iso_claims;
        return;
    }
    if (reload_claims && start==reload_addrs[reload_claims-1]) {
        assert(size==4 && !clock_stores && reload_claims==reload_maps+1);
        --reload_claims;
        return;
    }
    if (state_claims && start==state_addrs[state_claims-1]) {
        assert(size==4 && !clock_stores && state_claims==state_maps+1);
        --state_claims;
        return;
    }
    if (clock_active && clock_claims) {
        assert(size==4 && start==clock_addr(clock_claims-1));
        --clock_claims;
        return;
    }
    if (policy_claimed) {
        assert(!policy_mapped && start==snapshot_addr(policy_next) && size==sizeof(u32));
        policy_claimed=false;
        ++policy_next;
        return;
    }
    assert(mac_claims==mac_maps+1);
    --mac_claims;
    assert(start==mac_starts[mac_claims] && size==mac_sizes[mac_claims]);
}
static u8 dma_block[S31_RX_DMA_BYTES];

static int dma_set_mask_and_coherent(void *dev, u64 mask)
{
    assert(dev==&dma_pdev.dev);
    assert(mask == UINT32_MAX);
    return 0;
}
static void *dma_alloc_coherent(void *dev, size_t size, dma_addr_t *dma, int flags)
{
    assert(dev==&dma_pdev.dev);
    assert(size == sizeof(dma_block) && flags == GFP_KERNEL && !dma_allocs++);
    *dma = mac_dma_handle();
    /* Model a fresh zeroed coherent allocation, not prior test contents. */
    memset(dma_block, 0, sizeof(dma_block));
    return dma_block;
}
static void dma_free_coherent(void *dev, size_t size, void *cpu, dma_addr_t dma)
{
    assert(dev==&dma_pdev.dev);
    assert(size == sizeof(dma_block) && cpu == dma_block &&
           dma == mac_dma_handle());
    assert(dma_allocs == 1 && !dma_frees++);
    assert(dma_block[0] == 0xa8 && dma_block[3] == 0x82);
    assert(!memcmp(dma_block + S31_RX_DMA_DESC_BYTES - 4, "\0\0\0\0", 4));
}
static int system_state=SYSTEM_RUNNING;
static int s31_icg_bench_lock;
struct pid { int id; };
static struct pid tg={1}, foreign={2};
static struct pid *current=&tg;
""" + ana_defs + ana_enum + r"""
struct s31_phy_worker {
    struct pid *tgid;
    u64 generation;
    bool started, bb_read, bb_written, fe_read, ana_idle, xtal_read, xtal_written;
    bool rf_read,rf_written,clock_seen,fe_clock_seen,clock_pair_seen;
    bool bias_read_seen,bias_test_seen,bias_bit1_seen,bias_vendor_seen;
    u32 bb_value;
};
struct s31_cal_handle { const void *owner; u64 generation; };
struct s31_cal_lease { unsigned phase; struct s31_cal_handle live; };
struct s31_prepared_session {
    struct s31_cal_lease lease;
    struct s31_cal_handle handle;
};
struct s31_runtime {
    bool closed;
    struct s31_prepared_session session;
    u64 deadline_ms, serviced_ms, started_ms;
};
struct s31_prepared_bench;
struct s31_icg_bench {bool granted; struct s31_prepared_bench *runtime_owner; void *fe,*pmu,*ana,*bb80,*lp_aon,*lp_peri,*tsens,*cmd_ram,*fe_update,*rx_agc,*rx_bb_a4,*rx_bb,*rx_fe,*rx_noise[2],*hp,*timg0,*timg_tee,*timg_pms_self,*timg_pms_timer; unsigned sar_checks;};
struct work_struct {int unused;};
#define to_delayed_work(work) (work)
""" + freq_ana_enum + r"""
struct s31_prepared_journal { u32 expected[2]; int (*check)(struct s31_prepared_journal *); };
struct s31_prepared_bench {
    u32 rx_dma_capacity;
    struct s31_runtime *runtime;
    struct s31_prepared_session session;
    bool runtime_enabled,worker_bias_read,worker_bias_test,worker_bias_bit1,worker_bias_ctrl;
    bool worker_bias_vendor,worker_bias_bit1_attempted, runtime_bbpll_m0;
    bool worker_rf_pwr, worker_rf_observe, worker_rf_status_active, bbpll_route_attempted;
    bool worker_sw_timing,worker_sw_timing_pending,worker_bbpll_reg4;
    bool worker_powered_reg4,worker_powered_reg4_pending;
    bool worker_adc_digital,worker_adc_digital_pending,worker_master_trial;
    bool worker_pwdet_fe_inventory, worker_pwdet_fe_partial;
    bool worker_analog_inventory, worker_tsens_dac, worker_rc, worker_filter, worker_rfpll, worker_rfpll_freq, worker_rfpll_cap, worker_rfpll_ch7;
    bool worker_post_cap;
    bool worker_sar2_xtal, worker_rx_bootstrap, worker_rx_active, worker_rx_analog, worker_rx_noise, worker_rx_dma, worker_rx_clock_on;
    bool worker_mac_rx, worker_mac_policy, worker_mac_tx, worker_mac_response, worker_mac_clock;
    bool worker_mac_rx_survey, worker_mac_on_base, worker_mac_on_rx_analog, worker_mac_on_rx_state;
    bool worker_mac_on_rx_reload, worker_mac_on_rx_format, worker_mac_on_rx_enable;
    bool worker_mac_on_rx_window, worker_mac_rx_format_d92;
    bool worker_mac_rx_beacon_reload_d93;
    bool worker_mac_on_rx_release;
    bool worker_mac_on_rx_sniffer;
    bool worker_mac_on_rx_coex, mac_rx_coex_on;
    bool worker_mac_on_rx_phy_snapshot, worker_mac_on_rx_lp_route, worker_mac_on_rx_lp_root;
    bool worker_mac_on_rx_d71, worker_mac_on_rx_d72, worker_d70b2_xtal_diag;
    bool worker_mac_on_tx_isolation;
    unsigned mac_on_base_attempted, mac_on_base_verified;
    unsigned mac_clock_attempted, mac_clock_verified;
    struct s31_prepared_journal journal;
    bool mac_rx_wifipwr_on;
    bool worker_mac_on_rx_d74, worker_mac_on_rx_d75, worker_mac_on_rx_d78;
    bool worker_mac_on_rx_d73, mac_rx_d73_coex_on, d73_uncertain;
    u32 d72_check_gate;
    struct s31_rx_pbus_journal rx_pbus;
    enum s31_freq_ana_state freq_ana_state;
    u32 freq_ana_observed, freq_ana_verified, freq_ana_command;
    const char *freq_ana_phase, *freq_ana_boundary;
    unsigned worker_pwdet_fe_stores;
    unsigned worker_master_stores;
    bool worker_pbus_read,worker_pbus_inverse,worker_pbus_group,worker_pbus_pending,worker_pbus_debug;
    bool worker_bias_m0_test, worker_bias_m0_store_pending;
    u32 bbpll_compare_latch[2];
    void *sys,*lp;
    u32 xtal;
    struct s31_icg_bench *b;
    u32 held_fe[3];
    bool worker_write,worker_bb_checked,worker_fe_off;
    unsigned worker_fe_stage,worker_freq_stage;
    bool worker_freq,worker_xtal,worker_xtal_checked;
    bool worker_rf,worker_rf_attempted;
    bool worker_clock,worker_clock_seen;
    bool worker_fe_clock,worker_fe_clock_attempted;
    bool worker_clock_pair,worker_data_attempted,worker_bb80_attempted;
    u32 worker_bb80;
    u32 worker_clock_saved[5];
    u32 ana_power_expected;
    u32 worker_rf_saved;
    u32 held_ana[S31_ANA_OBS_COUNT];
    struct work_struct expiry;
    u64 expiry_generation;
    void *dev;
};
struct file {void *private_data;};
static u32 sys[0x34/4],fe[0x8a8/4],lp[0x5c/4];
static const struct { u32 *addr; u32 value; } rx_registers[] = {
    { &rx_agc[0x13c/4], 0x933a2345 }, { &rx_agc[0x094/4], 0x92222339 },
    { &rx_agc[0x02c/4], 0x1256cf01 }, { &rx_agc[0x05c/4], 0x92200bb8 },
    { &rx_fe, 0xabc9f4f0 }, { &rx_agc[0x02c/4], 0x3256cf01 },
    { &rx_agc[0x128/4], 0xd2222345 },
    { &rx_agc[0x064/4], 0x81825 }, { &rx_agc[0x114/4], 0x81825 },
    { &rx_bb[(0x70-4)/4], 0x8c7 }, { &rx_bb_a4, 0x1721f },
    { &rx_bb[0], 0xa3334567 }, { &rx_bb[(0x10-4)/4], 0x852a1 },
    { &rx_bb[(0x18-4)/4], 0x600030 }, { &rx_bb[(0x1c-4)/4], 0x010000a0 },
    { &rx_bb[(0x20-4)/4], 0x180 }, { &rx_bb[(0x28-4)/4], 0xc0403020 },
    { &rx_bb[(0x2c-4)/4], 0x01000080 }, { &rx_bb[(0x78-4)/4], 0x30700001 },
    { &rx_agc[0x044/4], 0xfe3fe1fe }, { &rx_agc[0x048/4], 0xff7da4f3 },
    { &rx_agc[0x104/4], 0x06acc7c8 }, { &rx_agc[0x124/4], 0xb2208553 },
};
static u32 pmu[0x400/4],ana[0x40/4];
static u32 bb80;
static struct s31_icg_bench b={.fe=fe,.pmu=pmu,.ana=ana,.bb80=&bb80};
static struct s31_runtime r;
static struct s31_prepared_bench p={.runtime=&r,.sys=sys,.lp=lp,.b=&b};
static void *s31_owner_dev;
static struct s31_phy_worker w;
static struct file file={&w};
static struct s31_prepared_bench *s31_worker_backend=&p;
static struct s31_phy_worker *s31_worker_owner=&w;
static bool s31_icg_bench_fault,privileged;
static unsigned reads,writes,checks,bad_check,bad_read,now_calls,expire_at,delay_calls;
static bool ana_drift, model_ana, grant_lost;
enum bias_fault { BIAS_OK, BIAS_ECHO, BIAS_BUSY, BIAS_REPEAT, BIAS_DEADLINE,
                  BIAS_GRANT, BIAS_FINAL, BIAS_BBPLL, BIAS_BURST, BIAS_LATE, BIAS_MARGIN, BIAS_CLOCK, BIAS_POWER, BIAS_ROUTE, BIAS_PERIF_POWER, BIAS_MASTER0_DRIFT, BIAS_FINAL_DATA };
static enum bias_fault bias_fault;
static unsigned ana_writes, ana_commands, slave_writes;
static bool model_trial, model_bit1, model_control, model_vendor;
static unsigned trial_fault_at, master0_pre_store_at;
enum rf_fault {
    RF_OK, RF_BASELINE, RF_NO_BB_I2C, RF_BAD_SDM, RF_UNSTABLE_SDM,
    RF_GRANT, RF_EXPIRED, RF_BUSY, RF_CLOCK, RF_POWER_ON, RF_POWER_OFF,
    RF_BIAS_LATCH, RF_INVERSE, RF_TIMING, RF_HP_POWER, RF_PERI, RF_PAUSE_DRIFT,
    RF_STATUS_TRANSITION, RF_STATUS_STICKY, RF_STATUS_OTHER,
    RF_STATUS_EARLY, RF_TIMING_OFF, RF_TIMING_OFF_OTHER,
    RF_TIMING_DELAYED, RF_TIMING_STUCK, RF_TIMING_LOST_GRANT, RF_FINAL_CASES
};
enum final_fault {
    FINAL_CHANGED, FINAL_STABLE_OTHER, FINAL_VARIATION, FINAL_SLOW_CHECKS,
    FINAL_SHORT_LEASE, FINAL_WINDOW, FINAL_LATE_COMPLETION, FINAL_FIXED_CASES
};
enum final_boundary_fault {
    FINAL_GRANT, FINAL_EXPIRY, FINAL_POWER, FINAL_CLOCK0, FINAL_CLOCK1,
    FINAL_CLOCK2, FINAL_CLOCK3, FINAL_OTHER_LATCH, FINAL_TIMING, FINAL_WRITE, FINAL_BOUNDARY_FAULTS
};
enum final_command_fault {
    FINAL_BUSY, FINAL_WR, FINAL_RESERVED, FINAL_UDF, FINAL_OVF, FINAL_END, FINAL_LOCK,
    FINAL_COMMAND_FAULTS
};
enum {
    FINAL_OPS=11, FINAL_COMMANDS=4,
    FINAL_COMMAND_CASES=FINAL_FIXED_CASES+FINAL_BOUNDARY_FAULTS*FINAL_OPS,
    RF_FAULT_COUNT=RF_FINAL_CASES+FINAL_COMMAND_CASES+FINAL_COMMAND_FAULTS*FINAL_COMMANDS
};
static const unsigned final_command_steps[]={2,3,7,8};
static unsigned final_case, final_step;
static u32 final_initial;
static char final_diagnostic[256];
static unsigned final_success_logs, pbus_logs;
static const u32 final_varied_results[]={0x00c00866,0x00cf0866,0x00c30866,0x00c90866};
static void *final_poll_addr;
static u64 final_ready_us;

enum pbus_case {
    PBUS_OK, PBUS_OLD_STATUS, PBUS_PREFLIGHT, PBUS_BUSY_SET, PBUS_BUSY_INVERSE,
    PBUS_WRONG_SET, PBUS_WRONG_INVERSE, PBUS_BAD_STATUS, PBUS_CONFIG_DRIFT,
    PBUS_BB_DRIFT, PBUS_POLL_GRANT, PBUS_POLL_DEADLINE, PBUS_SHORT_LEASE,
    PBUS_DROP, PBUS_STORE_GRANT=PBUS_DROP+9, PBUS_STORE_DEADLINE=PBUS_STORE_GRANT+9,
    PBUS_CASE_COUNT=PBUS_STORE_DEADLINE+9
};
static unsigned pbus_case, pbus_stores, pbus_busy_reads, pbus_store_checks[9];
static bool pbus_deadline_injected;
static const unsigned pbus_store_offsets[]={0x88c,0x884,0x884,0x884,0x884,0x884,0x884,0x88c,0x884};
static const u32 pbus_store_words[]={
    0x3bf87fff,0x5ffa0001,0x5ffac00b,0x5ffac009,0x5ffa800b,0x5ffa8009,
    0x5ffa8008,0x3ff87fff,0x5ffa0000
};

static u32 model_window_active_ctrl(void)
{
    return p.worker_mac_rx_beacon_reload_d93 ? MAC_D93_ACTIVE_CTRL : MAC_ORIGINAL_CTRL;
}

static void mock_dev_info(const char *fmt, ...)
{
    if (strstr(fmt,"S31_MAC_RX_WINDOW_STORE ")==fmt) {
        char row[100], expected[100];
        va_list args;
        unsigned edge=++window_logs;

        assert(window_active() && edge==window_stores+1 && edge<=2);
        va_start(args,fmt);
        assert(vsnprintf(row,sizeof(row),fmt,args)<(int)sizeof(row));
        va_end(args);
        snprintf(expected,sizeof(expected),"S31_MAC_RX_WINDOW_STORE attempt=%u addr=20104080 value=%08x\n",
                 edge,edge==1 ? model_window_active_ctrl() : MAC_DISABLED_CTRL);
        assert(!strcmp(row,expected));
        return;
    }
    if (!strncmp(fmt,"S31_D78_BRX ",12)) {
        char row[512];
        va_list args;
        const char *reasons[]={
            [D78_OK]="ok", [D78_MPDU_CLAIM]="claim", [D78_MPDU_MAP]="map",
            [D78_BRX_CLAIM]="claim", [D78_BRX_MAP]="map",
            [D78_MPDU_CUTOFF]="between-loads", [D78_BRX_CUTOFF]="post-guard",
            [D78_MPDU_ONES]="all-ones", [D78_BRX_ONES]="all-ones",
            [D78_PREPIN]="not-reached",
        };

        assert(d78_case && !d78_logs++);
        va_start(args,fmt);
        assert(vsnprintf(row,sizeof(row),fmt,args)<(int)sizeof(row));
        va_end(args);
        bool skipped=d75_case==D75_DROP_ENABLE || d75_case==D75_PARTIAL_ENABLE;
        assert(strstr(row,d78_case==D78_OK && !skipped ? " valid=1 " : " valid=0 "));
        char expected[48];
        snprintf(expected,sizeof(expected)," reason=%s\n",skipped ? "not-reached" : reasons[d78_case]);
        assert(strstr(row,expected));
        return;
    }
    if (d78_case==D78_PREPIN && strstr(fmt,"S31_MAC_RX_WINDOW outcome=skipped")==fmt) {
        assert(!window_summary++);
        return;
    }
    if (d78_case==D78_PREPIN &&
        (strstr(fmt,"S31_MAC_RX_FORMAT outcome=")==fmt ||
         strstr(fmt,"S31_MAC_RX_RELOAD outcome=")==fmt ||
         strstr(fmt,"S31_MAC_RX_ENABLE outcome=")==fmt ||
         strstr(fmt,"S31_MAC_TX_ISOLATION outcome=")==fmt ||
         strstr(fmt,"S31_MAC_RX_STATE outcome=")==fmt ||
         strstr(fmt,"S31_MAC_ON_BASE outcome=")==fmt))
        return;
    if (d75_case && !strncmp(fmt, "S31_MAC_RX_WINDOW outcome=", 26)) {
        if (strstr(fmt, "outcome=")) {
            va_list args;
            bool normal=d75_case==D75_OK;
            bool inverse=normal || d75_case==D75_DROP_SET || d75_case==D75_DROP_ENABLE;
            bool disable=normal || d75_case==D75_DROP_ENABLE || d75_case==D75_DROP_RESTORE;

            assert(!window_summary++);
            va_start(args,fmt);
            assert(!strcmp(va_arg(args,const char *),normal ? "observed" : "failed"));
            (void)va_arg(args,const char *);
            const char *evidence=va_arg(args,const char *);
            assert(!strcmp(evidence,(normal || d75_case==D75_DROP_ENABLE) ? "no-frame-evidence" : "unverified"));
            assert(!va_arg(args,unsigned) && !va_arg(args,unsigned));
            assert(va_arg(args,int)==200000);
            (void)va_arg(args,s64);
            assert(va_arg(args,int)==disable);
            assert(va_arg(args,int)==inverse);
            assert(va_arg(args,int)==1);
            va_end(args);
        }
        return;
    }
    if (!strncmp(fmt,"S31_MAC_ON_BASE_STORE ",22)) {
        va_list args;
        unsigned attempt, value;

        va_start(args,fmt);
        attempt=va_arg(args,unsigned);
        value=va_arg(args,unsigned);
        va_end(args);
        assert(base_case && attempt==++base_store_logs && attempt<=base_stores);
        assert(value==(attempt==1 ? mac_dma_handle() : MAC_ORIGINAL_BASE));
    }
    if (!strncmp(fmt,"S31_MAC_CLOCK_STORE ",20)) {
        va_list args;
        unsigned phase, from, to;

        va_start(args,fmt);
        phase=va_arg(args,unsigned);
        from=va_arg(args,unsigned);
        to=va_arg(args,unsigned);
        va_end(args);
        assert(clock_active && phase==++clock_store_logs && phase<=clock_stores);
        assert(from==clock_sequence[phase-1] && to==clock_sequence[phase]);
    }
    if (!strncmp(fmt,"S31_MAC_CLOCK_WORD ",19))
        ++clock_word_logs;
    if (!strncmp(fmt,"S31_MAC_CLOCK_RESET_REQUIRED ",29))
        ++clock_summary_logs;
    if (!strncmp(fmt, "S31_MAC_POLICY_WORD ", sizeof("S31_MAC_POLICY_WORD ")-1) ||
        !strncmp(fmt, "S31_MAC_TX_WORD ", sizeof("S31_MAC_TX_WORD ")-1) ||
        !strncmp(fmt, "S31_MAC_RESPONSE_WORD ", sizeof("S31_MAC_RESPONSE_WORD ")-1)) {
        unsigned long long generation;
        unsigned addr, reads, first, second;
        unsigned index=policy_word_logs++;
        char line[256];
        va_list args;

        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(policy_case && mac_logs==1 && !policy_claimed && !policy_mapped);
        const char *prefix=response_phase ? "S31_MAC_RESPONSE_WORD " :
            tx_phase ? "S31_MAC_TX_WORD " : "S31_MAC_POLICY_WORD ";
        assert(!strncmp(line,prefix,strlen(prefix)));
        assert(sscanf(strchr(line,' ')," generation=%llu addr=%x reads=%u pair=%x/%x",
                      &generation,&addr,&reads,&first,&second)==5);
        assert(generation==1 && index<snapshot_count() && addr==snapshot_addr(index));
        assert(reads==(policy_reads<=2*index ? 0 : policy_reads==2*index+1 ? 1 : 2));
        bool fault=index==(tx_phase ? 1 : 0);
        assert(first==(!reads || (fault && policy_case==POLICY_ONES) ? U32_MAX : policy_value(index)));
        assert(second==(reads<2 || (fault && policy_case==POLICY_ONES) ? U32_MAX :
                        policy_value(index) ^ (fault && policy_case==POLICY_UNSTABLE)));
        if (response_phase) {
            int q;
            char field[32];

            assert(sscanf(strstr(line," q=")," q=%d field=%31s",&q,field)==2);
            assert(q==(index<6 ? (int)(index%3) : -1));
            assert(!strcmp(field,index<3 ? "policy_bits_30_31" :
                                index<6 ? "policy_bit_16" : "ack_test_bits_0_1"));
        } else if (tx_phase) {
            int q, valid, enabled;
            bool pair=index<5 && reads==2 && first!=U32_MAX && first==second;

            assert(sscanf(strstr(line," q=")," q=%d valid_bit=%d enabled_bit=%d",
                          &q,&valid,&enabled)==3);
            assert(q==(index<5 ? (int)index : -1));
            assert(valid==(pair ? (int)!!(first & BIT(30)) : -1));
            assert(enabled==(pair ? (int)!!(first & BIT(31)) : -1));
        }
    }
    if (!strcmp(fmt,"%s_RESET_REQUIRED generation=%llu outcome=%s stage=%s completed=%u total=%zu\n") ||
        !strncmp(fmt,"S31_MAC_TX_RESET_REQUIRED ",sizeof("S31_MAC_TX_RESET_REQUIRED ")-1)) {
        const char *stage=policy_case==POLICY_OK ? "stable" :
            policy_case==POLICY_CLAIM ? "claim" : policy_case==POLICY_MAP ? "map" :
            policy_case==POLICY_ONES || policy_case==POLICY_UNSTABLE ? "pair" :
            policy_case==POLICY_LEASE ? "entry" :
            policy_case==POLICY_GUARD+2*snapshot_count() ? "final" : "guard";
        char line[256], outcome[16], observed_stage[16];
        unsigned long long generation;
        unsigned completed, total;
        va_list args;

        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        const char *prefix=response_phase ? "S31_MAC_RESPONSE_RESET_REQUIRED " :
            tx_phase ? "S31_MAC_TX_RESET_REQUIRED " : "S31_MAC_POLICY_RESET_REQUIRED ";
        assert(!strncmp(line,prefix,strlen(prefix)));
        assert(sscanf(strchr(line,' ')," generation=%llu outcome=%15s stage=%15s completed=%u total=%u",
                      &generation,outcome,observed_stage,&completed,&total)==5);
        assert(generation==1 && total==snapshot_count() && policy_word_logs==total && !policy_summary_logs++);
        assert(!strcmp(outcome,policy_case==POLICY_OK ? "observed" : "failed"));
        assert(!strcmp(observed_stage,stage));
        assert(completed==policy_reads/2-(policy_case==POLICY_ONES || policy_case==POLICY_UNSTABLE));
        if (response_phase) {
            assert(!strstr(line,"inventory="));
            if (clock_case && policy_case==POLICY_OK) {
                clock_active=true;
                policy_started=false;
            }
        } else if (tx_phase) {
            assert(strstr(line,"inventory=partial"));
            if (response_case && response_case!=RESPONSE_BLOCKED_TX) {
                assert(policy_case==POLICY_OK && policy_reads==2*ARRAY_SIZE(tx_addrs));
                response_phase=true;
                policy_case=response_case>=RESPONSE_GRANT ? POLICY_GUARD+1 : response_case;
                policy_reads=policy_ctrl_reads=policy_next=policy_word_logs=policy_summary_logs=0;
                policy_started=false;
                if (response_case==POLICY_LEASE)
                    now=r.deadline_ms-S31_MAC_RESPONSE_MS;
            }
        } else if (tx_case && tx_case!=TX_BLOCKED) {
            assert(policy_case==POLICY_OK && policy_reads==2*ARRAY_SIZE(policy_addrs));
            tx_phase=true;
            policy_case=tx_case;
            policy_reads=policy_ctrl_reads=policy_next=policy_word_logs=policy_summary_logs=0;
            policy_started=false;
            if (tx_case==POLICY_LEASE)
                now=r.deadline_ms-S31_MAC_TX_MS;
        }
    }
    if (!strncmp(fmt, "S31_MAC_RX_BASE ", sizeof("S31_MAC_RX_BASE ")-1)) {
        const char *encoding = "encoding=unverified";
        const char *window = "forward_c70=ffffffff/ffffffff";
        char line[256];
        va_list args;

        if (mac_case==MAC_OK || mac_case==MAC_RESTORE || mac_case==MAC_WINDOW_RESTORE)
            encoding = "encoding=exact";
        if (mac_case==MAC_D51_OK || mac_case==MAC_D51_RESTORE || mac_case==MAC_D51_GUARD)
            encoding = "encoding=d51-observed";
        if (strcmp(encoding,"encoding=unverified"))
            window = "forward_c70=2f000000/2f000000";
        if (mac_case==MAC_D51_WINDOW || mac_case==MAC_EXACT_WINDOW)
            window = "forward_c70=2e000000/2e000000";
        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(mac_case && !mac_logs++);
        assert(strstr(line,encoding));
        assert(strstr(line,window));
        if (policy_case==POLICY_LEASE)
            now=r.deadline_ms-S31_MAC_POLICY_MS;
        assert(strstr(line,mac_dma_pinned() ? "pinned=1 armed=0" : "pinned=0 armed=0"));
    }
    if (!strncmp(fmt, "S31_RC_MEASURE_RESET_REQUIRED ", 30)) {
        char line[512];
        va_list args;

        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        if (p.worker_filter) {
            unsigned raw, code;

            assert(sscanf(line,"S31_RC_MEASURE_RESET_REQUIRED generation=1 "
                               "outcome=read-completed raw=%x code=%u",&raw,&code)==2);
            assert(code==filter_code && raw==(0x80 | code));
        } else {
            assert(strstr(line,"generation=1 outcome=read-completed raw=b7 code=55"));
            assert(strstr(line,"params=35,13,15,12,29,18"));
        }
        assert(strstr(line,"gate_mask=04 gate=a1 cal_mask=01 cal=e6"));
        assert(strstr(line,"route=00002004 selector=0000f7ff ctrl0=002f0669 ctrl1=00e6136b"));
        ++rc_logs;
    }
    if (!strncmp(fmt, "S31_FILTER_PROGRAM_RESET_REQUIRED ",
                 sizeof("S31_FILTER_PROGRAM_RESET_REQUIRED ")-1)) {
        va_list args;

        assert(p.worker_filter && measure_logs==1 && rc_logs==1 && !master_logs);
        assert(filter_selects==4);
        va_start(args,fmt);
        assert(va_arg(args,u64)==1);
        assert(va_arg(args,int)==(int)filter_code);
        assert(va_arg(args,int)==18);
        assert(!memcmp(va_arg(args,const u8 *),filter_order,18));
        assert(va_arg(args,int)==18);
        assert(!memcmp(va_arg(args,const u8 *),filter_values,18));
        assert(va_arg(args,int)==18);
        assert(!memcmp(va_arg(args,u8 *),filter_values,18));
        assert(va_arg(args,unsigned)==filter_changed);
        assert(va_arg(args,unsigned)==18+2*filter_changed);
        s64 elapsed=va_arg(args,s64);
        assert(elapsed>0 && elapsed<4000000);
        assert(va_arg(args,u32)==0x2004);
        assert(va_arg(args,u32)==0xf7ff);
        assert(va_arg(args,u32)==0x002f0669);
        assert(va_arg(args,u32)==(0x0f67u | ((u32)filter_values[17]<<16)));
        va_end(args);
        ++filter_logs;
        if (p.worker_rfpll && rfpll_case==RFPLL_ENDPOINT)
            ana[1]^=BIT(16);
    }
    if (!strncmp(fmt, "S31_RFPLL_CHGP_RESET_REQUIRED ",
                 sizeof("S31_RFPLL_CHGP_RESET_REQUIRED ")-1)) {
        bool success=rfpll_case<=RFPLL_LAST;
        bool timeout=rfpll_case==RFPLL_TIMEOUT || rfpll_case==RFPLL_PHASE_LATE;
        va_list args;

        assert(p.worker_rfpll && filter_logs==1 && !master_logs);
        va_start(args,fmt);
        assert(va_arg(args,u64)==1);
        assert(!strcmp(va_arg(args,const char *),
                       success ? "chgp-complete" : timeout ? "timeout" : "refused"));
        (void)va_arg(args,const char *);
        assert(va_arg(args,int)==(rfpll_commands > 1 ? rfpll_saved : 0));
        assert(va_arg(args,int)==6);
        const u8 *init_readback=va_arg(args,u8 *);

        if (success || timeout || rfpll_case==RFPLL_FINAL_READBACK)
            assert(!memcmp(init_readback,rfpll_init,6));
        unsigned baseline=va_arg(args,int);
        unsigned polls=va_arg(args,unsigned);

        assert(va_arg(args,int)==(int)polls);
        assert(!memcmp(va_arg(args,u8 *),rfpll_status,polls));
        assert(va_arg(args,int)==((success || rfpll_case==RFPLL_FINAL_READBACK ||
                                 rfpll_case==RFPLL_RESTORE) && rfpll_case!=RFPLL_HIGH));
        unsigned raw=va_arg(args,int);
        int done=va_arg(args,int), code=va_arg(args,int);
        unsigned derived=va_arg(args,int), final=va_arg(args,int);
        unsigned commands=va_arg(args,unsigned);
        s64 elapsed=va_arg(args,s64);

        assert(commands==rfpll_commands);
        if (success || timeout) {
            assert(baseline==rfpll_baseline && polls==rfpll_observed);
            assert(raw==(polls ? rfpll_status[polls-1] : 0));
            assert(done==success && code==(int)(raw&31));
            assert(derived==(success ? rfpll_derived[rfpll_code] : 0));
            assert(final==(success ? rfpll_final : (rfpll_saved&0x9f)|0x20));
            assert(elapsed>=20);
        }
        if (success) {
            assert(va_arg(args,u32)==0x2004);
            assert(va_arg(args,u32)==0xf7ff);
            assert(va_arg(args,u32)==0x002f0669);
            assert(va_arg(args,u32)==(0x0f62u | ((u32)rfpll_final<<16)));
        }
        va_end(args);
        ++rfpll_logs;
        if (p.worker_rfpll_freq && freq_case==FREQ_XTAL)
            p.xtal=39;
        if (p.worker_rfpll_freq && freq_case==FREQ_ENDPOINT)
            ana[S31_ANA_CONF1/4]^=BIT(4);
    }
    if (!strncmp(fmt, "S31_RFPLL_FREQ_ANA_VERIFIED ",
                 sizeof("S31_RFPLL_FREQ_ANA_VERIFIED ")-1)) {
        bool clear=++freq_edge_logs==1;
        bool edge=clear ? freq_clears() : freq_case==FREQ_PAIRED ||
                                       freq_case==FREQ_SET_OFF_STAGE;
        unsigned before=clear || !freq_clears() ? 0x2900e448 : 0x2100e448;
        unsigned after=edge ? before^BIT(27) : before;
        va_list args;

        assert(freq_edge_logs<=2);
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),clear ? "restart-bit5-clear" :
                                                        "restart-bit6-set"));
        assert(va_arg(args,u32)==(clear ? 0x01080062u : 0x01680062u));
        assert(va_arg(args,u32)==0x62);
        assert(va_arg(args,int)==(clear ? 0x08 : 0x68));
        assert(va_arg(args,u32)==before && va_arg(args,u32)==after);
        assert(va_arg(args,int)==edge);
        va_end(args);
    }
    if (!strncmp(fmt, "S31_RFPLL_FREQ_RESET_REQUIRED ",
                 sizeof("S31_RFPLL_FREQ_RESET_REQUIRED ")-1)) {
        bool snapshots=freq_success() || cap_sampled();
        bool done=snapshots || freq_case==FREQ_FINAL_SDM || freq_case==FREQ_FINAL_RESERVE;
        bool timeout=freq_case==FREQ_TIMEOUT || freq_case==FREQ_PHASE_LATE ||
                     freq_case==FREQ_FINAL_RESERVE || freq_case==CAP_DEADLINE;
        bool edge=done && freq_case!=FREQ_STALE_DONE && freq_case!=CAP_HIGH;
        unsigned sdm_reads=snapshots ? 4 : freq_case==FREQ_FINAL_SDM ? 1 : 0;
        va_list args;

        assert(p.worker_rfpll_freq && rfpll_logs==1 && !freq_logs && !master_logs);
        va_start(args,fmt);
        assert(va_arg(args,u64)==1);
        assert(!strcmp(va_arg(args,const char *),
                       done && freq_success() ?
                       (edge ? "done-edge" : "done-observed") :
                       timeout ? "timeout" : "refused"));
        const char *stage=va_arg(args,const char *);
        if (cap_sampled())
            assert(!strcmp(stage,freq_success() ? "restore" : "cap-transfer"));
        assert(va_arg(args,int)==(p.worker_rfpll_ch7 ? 7 : 6));
        assert(va_arg(args,int)==(p.worker_rfpll_ch7 ? 2442 : 2437));
        assert(va_arg(args,int)==(p.worker_rfpll_ch7 ? 0x18b3333 : 0x189dddd));
        assert(va_arg(args,int)==(freq_edge_logs==2));
        assert(va_arg(args,int)==(freq_commands>=FREQ_CLEAR_INDEX-6 ? freq_baseline() : 0));
        unsigned polls=va_arg(args,unsigned);

        assert(polls==freq_polls);
        assert(va_arg(args,int)==(polls ? freq_status[0] : 0));
        assert(va_arg(args,int)==(polls ? freq_status[polls-1] : 0));
        assert(va_arg(args,int)==(int)polls);
        assert(!memcmp(va_arg(args,u8 *),freq_status,polls));
        assert(va_arg(args,int)==edge);
        assert(va_arg(args,int)==done);
        assert(va_arg(args,unsigned)==sdm_reads && va_arg(args,int)==4);
        const u8 *sdm=va_arg(args,u8 *);
        if (snapshots)
            assert(!memcmp(sdm,p.worker_rfpll_ch7 ? (u8[]){0x31,0x66,0x66,0xe3} :
                           (u8[]){0x31,0x3b,0xbb,0xe5},4));
        assert(va_arg(args,unsigned)==(snapshots ? 3u : 0u));
        assert(va_arg(args,int)==(snapshots ? 0x99 : 0));
        assert(va_arg(args,int)==(freq_case==CAP_LOW ? 0x80 : snapshots ? 0x86 : 0));
        assert(va_arg(args,int)==(snapshots ? 0x7d : 0));
        assert(va_arg(args,unsigned)==freq_commands);
        assert(va_arg(args,u32)==0x2004);
        unsigned selector=va_arg(args,u32);
        if (freq_success() || (timeout && freq_case!=CAP_DEADLINE) ||
            freq_case==FREQ_FINAL_SDM || freq_case==CAP_BAD_READ)
            assert(selector==0xf7ff);
        u32 observed=va_arg(args,u32);
        u32 verified=va_arg(args,u32);
        assert(verified==(freq_clears() && freq_edge_logs &&
                         freq_case!=FREQ_PAIRED && freq_case!=FREQ_SET_OFF_STAGE ?
                         0x2100e448u : 0x2900e448u));
        if (freq_case==FREQ_PAIRED)
            assert(observed==0x2900e448 && freq_edge_logs==2);
        if (freq_success() && !freq_clears())
            assert(observed==0x2900e448 && freq_edge_logs==2);
        if (freq_case==FREQ_ANA_CLEAR || freq_case==FREQ_ANA_WRONG_BYTE ||
            freq_case==FREQ_ANA_STALE_BYTE)
            assert(observed==0x2100e448);
        if (freq_case==FREQ_ANA_REASSERT)
            assert(observed==0x2900e448);
        va_end(args);
        ++freq_logs;
    }
    if (strstr(fmt,"S31_MAC_RX_SNIFFER_STORE ")==fmt ||
        strstr(fmt,"S31_MAC_RX_SNIFFER_VERIFIED ")==fmt) {
        bool verified=strstr(fmt,"VERIFIED")!=NULL;
        unsigned edge=verified ? ++sniffer_verified : ++sniffer_logs;
        va_list args;

        assert(window_active() && sniffer_case && edge<=6 && window_analog==20);
        assert(window_stores==(edge<=3 ? 0u : 2u));
        assert(release_verified==(edge<=3 ? 0u : 2u));
        assert(mac_regs[0]==MAC_DISABLED_CTRL && fe[0x890/4]==0x4080ca50);
        assert(!dma_frees && iso_claims==ARRAY_SIZE(iso_addrs));
        va_start(args,fmt);
        assert(va_arg(args,unsigned)==edge);
        assert(va_arg(args,unsigned)==sniffer_words[verified ? edge : edge-1]);
        assert(va_arg(args,unsigned)==sniffer_words[edge]);
        va_end(args);
        assert(survey_regs[2]==sniffer_words[verified ? edge : edge-1]);
        if (verified) {
            assert(sniffer_reads>=4 && sniffer_stores==edge);
        } else {
            assert(sniffer_stores==edge-1 && sniffer_verified==edge-1);
            if (sniffer_case==SNIFF_PRE_GRANT+edge-1)
                grant_lost=true;
            if (sniffer_case==SNIFF_DESC && edge==2)
                dma_block[8]^=1;
            if (sniffer_case==SNIFF_TIME && edge==4)
                now_us+=4000001;
        }
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_RELEASE_STORE ")==fmt ||
        strstr(fmt,"S31_MAC_RX_RELEASE_VERIFIED ")==fmt) {
        bool verified=strstr(fmt,"VERIFIED")!=NULL;
        unsigned edge=verified ? ++release_verified : ++release_logs;
        u32 old=edge==1 ? 0x4080ca50 : 0x4080c850;
        u32 next=edge==1 ? 0x4080c850 : 0x4080ca50;
        va_list args;

        assert(window_active() && release_case() && edge<=2 && window_analog==20);
        assert((window_stores==2*(edge-1) || (d75_case && edge==2 && window_stores<2)) && mac_regs[0]==MAC_DISABLED_CTRL);
        if (sniffer_case)
            assert(sniffer_verified==3 && survey_regs[2]==0x3e440);
        assert(!dma_frees && iso_claims==ARRAY_SIZE(iso_addrs));
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),edge==1 ? "release" : "restore"));
        assert(va_arg(args,unsigned)==(verified ? next : old));
        if (!verified)
            assert(va_arg(args,unsigned)==next);
        va_end(args);
        assert(fe[0x890/4]==(verified ? next : old));
        assert(p.rx_pbus.status==(verified ? next : old));
        if (!verified) {
            assert(release_stores==edge-1);
            if (window_case==(edge==1 ? REL_PRE_GRANT : REL_RESTORE_GRANT))
                grant_lost=true;
            if (window_case==(edge==1 ? REL_PRE_TIME : REL_RESTORE_TIME))
                now_us+=4000001;
        } else {
            assert(release_stores==edge);
        }
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_WINDOW_RAW ")==fmt) {
        assert(window_active() && window_stores==(d75_case==D75_DROP_ENABLE ? 1 : 2)*window_raw++);
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_WINDOW outcome=")==fmt) {
        va_list args;

        assert(window_case && !window_summary++ && iso_summary==1);
        assert(!dma_frees && clock_stores==2);
        if (window_skipped()) {
            assert(strstr(fmt,"outcome=skipped") && !window_stores && !window_analog);
            return;
        }
        va_start(args,fmt);
        const char *outcome=va_arg(args,const char *);
        const char *stage=va_arg(args,const char *);
        if (strcmp(outcome,window_success() ? "observed" : "failed"))
            fprintf(stderr,"window=%u d75=%u d78=%u d92=%u outcome=%s stage=%s stores=%u format=%08x\n",window_case,d75_case,d78_case,p.worker_mac_rx_format_d92,outcome,stage,d92_stores,reload_regs[1]);
        assert(!strcmp(outcome,window_success() ? "observed" : "failed"));
        assert(!strcmp(va_arg(args,const char *),window_raw_candidate() ? "raw-candidate" :
                       window_success() ? "no-frame-evidence" : "unverified"));
        unsigned changed_ctrl=va_arg(args,unsigned);
        unsigned changed_buffers=va_arg(args,unsigned);
        if (changed_ctrl!=window_raw_candidate() || changed_buffers!=window_raw_candidate())
            fprintf(stderr,"window=%u sniffer=%u counts=%u/%u\n",
                    window_case,sniffer_case,changed_ctrl,changed_buffers);
        assert(changed_ctrl==window_raw_candidate() && changed_buffers==window_raw_candidate());
        assert(va_arg(args,int)==200000);
        (void)va_arg(args,s64);
        assert(va_arg(args,int)==window_disable_verified());
        assert(va_arg(args,int)==window_success());
        assert(va_arg(args,int)==1);
        va_end(args);
        return;
    }
    if (strstr(fmt,"S31_MAC_TX_ISOLATION_WORD ")==fmt) {
        unsigned index=iso_words%ARRAY_SIZE(iso_addrs);
        va_list args;

        assert(iso_case && !iso_summary && enable_started && enable_stores<3);
        assert(enable_words==4*(enable_stores+1) && enable_rmbs==2*enable_stores);
        assert(iso_reads==2*++iso_words);
        assert(!strcmp(fmt,"S31_MAC_TX_ISOLATION_WORD stage=%s addr=%08x pair=%08x/%08x\n"));
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),enable_stages[enable_stores]));
        assert(va_arg(args,u32)==iso_addrs[index]);
        assert(va_arg(args,u32)==iso_value(index,enable_stores,0));
        assert(va_arg(args,u32)==iso_value(index,enable_stores,1));
        va_end(args);
        return;
    }
    if (strstr(fmt,"S31_MAC_TX_ISOLATION outcome=")==fmt) {
        va_list args;

        assert(iso_case && enable_summary==1 && !iso_summary++);
        assert(!strcmp(fmt,"S31_MAC_TX_ISOLATION outcome=%s stage=%s checkpoints=%u pairs=%u pinned=%u\n"));
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),iso_success() ? "observed" : "failed"));
        assert(!strcmp(va_arg(args,const char *),iso_results[iso_case].stage));
        assert(va_arg(args,unsigned)==iso_results[iso_case].checkpoints);
        assert(va_arg(args,unsigned)==iso_results[iso_case].pairs);
        assert(va_arg(args,int)==!iso_preflight_fault());
        if (window_case==WIN_PRE_DESC)
            dma_block[8]^=1;
        if (window_case==WIN_PRE_TX)
            iso_regs[0]^=1;
        if (window_case==WIN_PRE_FORMAT)
            reload_regs[0]^=BIT(16);
        va_end(args);
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_ENABLE_WORD ")==fmt) {
        unsigned index=enable_words++%4;
        u32 first, second;
        va_list args;

        assert(enable_started && enable_stores<3 && enable_words<=12);
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),enable_stages[enable_stores]));
        assert(va_arg(args,u32)==enable_addrs[index]);
        first=va_arg(args,u32);
        second=va_arg(args,u32);
        va_end(args);
        if (enable_case==ENABLE_CURSOR_UNSTABLE && enable_stores==1 && index==1)
            assert(first!=second);
        else {
            const u32 expected[]={MAC_DISABLED_CTRL|(enable_stores==1 ? BIT(31) : 0),
                                  0x12345,0x34567,0x80000000};
            assert(first==expected[index] && second==first);
        }
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_ENABLE_STORE ")==fmt) {
        va_list args;

        assert(enable_started && enable_stores<2 && enable_store_logs==enable_stores);
        assert(enable_words==4*(enable_stores+1) && enable_rmbs==2*(enable_stores+1));
        va_start(args,fmt);
        assert(va_arg(args,unsigned)==++enable_store_logs);
        assert(!strcmp(fmt,"S31_MAC_RX_ENABLE_STORE attempt=%u addr=20104080 value=%08x\n"));
        assert(va_arg(args,u32)==(MAC_DISABLED_CTRL|(enable_stores ? 0 : BIT(31))));
        va_end(args);
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_ENABLE outcome=")==fmt) {
        va_list args;

        assert(enable_case && !enable_summary++ && reload_summary==1);
        va_start(args,fmt);
        if (iso_case) {
            unsigned stores=iso_results[iso_case].stores;
            bool success=iso_success();

            assert(!strcmp(va_arg(args,const char *),success ? "observed" : "failed"));
            assert(!strcmp(va_arg(args,const char *),iso_results[iso_case].enable_stage));
            assert(va_arg(args,unsigned)==stores);
            assert(va_arg(args,unsigned)==(success ? 2 : stores ? stores-1 : 0));
            assert(va_arg(args,unsigned)==stores+success);
            assert(va_arg(args,int)==success);
            assert(va_arg(args,int)==!iso_preflight_fault());
            va_end(args);
            return;
        }
        assert(!strcmp(va_arg(args,const char *),enable_success() ? "observed" : "failed"));
        assert(!strcmp(va_arg(args,const char *),enable_results[enable_case].stage));
        assert(va_arg(args,unsigned)==enable_results[enable_case].stores);
        assert(va_arg(args,unsigned)==enable_results[enable_case].verified);
        assert(va_arg(args,unsigned)==enable_results[enable_case].checkpoints);
        assert(va_arg(args,int)==(int)enable_success());
        assert(va_arg(args,int)==1);
        va_end(args);
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_FORMAT_STORE ")==fmt) {
        assert(reload_prep() && reload_stores==2 && !prep_attempts && !prep_logs++);
        assert(!strcmp(fmt,"S31_MAC_RX_FORMAT_STORE addr=2010407c from=1000000c to=10000000\n"));
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_FORMAT outcome=")==fmt) {
        va_list args;
        assert(reload_prep() && !prep_summary++);
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),reload_success() && !iso_preflight_fault() ? "prepared" : "failed"));
        assert(va_arg(args,int)==(prep_attempt_expected() && !iso_preflight_fault()));
        assert(va_arg(args,int)==(reload_success() && !iso_preflight_fault()));
        u32 expected=va_arg(args,u32);
        if (iso_preflight_fault())
            assert(expected==0);
        else if (prep_attempt_expected())
            assert(expected==0x10000000);
        va_end(args);
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_RELOAD_STORE ")==fmt) {
        va_list args;

        assert(reload_case && reload_store_logs==reload_stores && reload_stores<4);
        va_start(args,fmt);
        assert(va_arg(args,unsigned)==reload_stores+1);
        assert(va_arg(args,u32)==reload_store_addrs[reload_stores]);
        (void)va_arg(args,u32);
        va_end(args);
        ++reload_store_logs;
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_RELOAD_WORD ")==fmt) {
        static const u32 addresses[]={0x2010407c,0x20104098,0x20104080,
                                     0x20104088,0x2010408c,0x20104c48};
        va_list args;

        assert(reload_case && reload_word_logs<ARRAY_SIZE(addresses));
        va_start(args,fmt);
        assert(va_arg(args,u32)==addresses[reload_word_logs++]);
        va_end(args);
        return;
    }
    if (strstr(fmt,"S31_MAC_RX_RELOAD outcome=")==fmt) {
        va_list args;
        unsigned verified, polls;

        assert(reload_case && !reload_summary++);
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),reload_success() && !iso_preflight_fault() ? "observed" : "failed"));
        (void)va_arg(args,const char *);
        assert(va_arg(args,unsigned)==reload_stores);
        verified=va_arg(args,unsigned);
        polls=va_arg(args,unsigned);
        assert(verified==(reload_success() && !iso_preflight_fault() ? 4 : reload_prep() ? reload_stores : reload_stores ? reload_stores-1 : 0));
        assert(polls==(reload_case==RELOAD_STUCK ? 16 : reload_case==RELOAD_RAW_ONES ||
                       reload_case==RELOAD_CTRL_DRIFT || reload_case==RELOAD_QUEUE_DRIFT ? 1 :
                       reload_stores==4 ? 2 : 0));
        assert(va_arg(args,unsigned)==(!reload_mapping_fault() && !iso_preflight_fault()));
        va_end(args);
        return;
    }
    if (!strncmp(fmt, "S31_MAC_RX_STATE_WORD ", sizeof("S31_MAC_RX_STATE_WORD ")-1)) {
        unsigned index=state_logs%6, checkpoint=state_logs/6;
        u32 first=state_value(index), second=first;
        va_list args;

        assert(state_case && checkpoint<4 && state_reads==2*(state_logs+1));
        assert(joint_event_reads>state_event_reads);
        state_event_reads=joint_event_reads;
        if (state_case>=STATE_FAULT && state_reads==state_target()+2) {
            if (state_fault()==STATE_UNSTABLE)
                second^=1;
            if (state_fault()==STATE_ONES)
                first=second=U32_MAX;
        }
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),state_stages[checkpoint]));
        assert(va_arg(args,u32)==state_addrs[index]);
        assert(va_arg(args,u32)==first);
        assert(va_arg(args,u32)==second);
        va_end(args);
        ++state_logs;
        if (state_case>=STATE_FAULT && state_fault()==STATE_GUARD && state_reads==state_target()) {
            clock_mac_regs[0]^=1;
            state_stopped=true;
        }
        return;
    }
    if (!strncmp(fmt, "S31_MAC_RX_STATE outcome=", sizeof("S31_MAC_RX_STATE outcome=")-1)) {
        unsigned pairs=state_preflight() ? 0 : state_case==STATE_OK ? 24 : state_target()/2;
        va_list args;

        assert(state_case && !state_summary++);
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),
                       state_case==STATE_OK && !state_preflight() ? "observed" : "failed"));
        assert(va_arg(args,unsigned)==pairs/6);
        assert(va_arg(args,unsigned)==pairs);
        va_end(args);
        return;
    }
    if (!strncmp(fmt, "S31_MAC_ON_RX_CHECK ", sizeof("S31_MAC_ON_RX_CHECK ")-1)) {
        static const char *const stages[]={"entry","active-first","active-second","final"};
        va_list args;

        assert(joint_active() && joint_checks<ARRAY_SIZE(stages));
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),stages[joint_checks++]));
        assert(va_arg(args,u32)==0x001be7ff);
        assert(va_arg(args,u32)==MAC_DISABLED_CTRL);
        assert(va_arg(args,u32)==MAC_ORIGINAL_BASE);
        assert(va_arg(args,u32)==fe[0x890/4]);
        assert(va_arg(args,u32)==fe[0x8a0/4]);
        assert(va_arg(args,u32)==fe[0x8a4/4]);
        assert(va_arg(args,u32)==rx_agc[0x30/4]);
        assert(va_arg(args,u32)==rx_agc[0x2c/4]);
        assert(va_arg(args,unsigned)>0);
        va_end(args);
        if (joint_case==JOINT_ENTRY)
            grant_lost=true;
        return;
    }
    if (!strncmp(fmt, "S31_MAC_ON_RX outcome=", sizeof("S31_MAC_ON_RX outcome=")-1)) {
        va_list args;

        assert(joint_active() && !joint_summary++);
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),joint_success() ? "restored" : "failed"));
        if (joint_success()) {
            assert(!strcmp(va_arg(args,const char *),"final"));
            assert(va_arg(args,unsigned)==12);
            assert(va_arg(args,unsigned)==2);
            assert(va_arg(args,unsigned)==2);
            assert(va_arg(args,unsigned)==2);
            assert(va_arg(args,unsigned)==2);
            assert(va_arg(args,unsigned)>0);
        }
        va_end(args);
        return;
    }
    if (!strncmp(fmt, "S31_MAC_ON_RX_RAW ", sizeof("S31_MAC_ON_RX_RAW ")-1) ||
        !strncmp(fmt, "S31_RX_RAW ", sizeof("S31_RX_RAW ")-1)) {
        static const char *const phases[] = { "before", "active-first", "active-second" };
        va_list args;

        unsigned *raw=joint_active() ? &joint_raw : &analog_rx_raw;
        assert(analog_rx_case && *raw<ARRAY_SIZE(phases));
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),phases[*raw]));
        assert(va_arg(args,u32)==0x300);
        assert(va_arg(args,u32)==(*raw ? 0x5000u : 0x4000u));
        assert(va_arg(args,int)==-256);
        assert(va_arg(args,int)==(*raw ? 16 : 0));
        va_end(args);
        ++*raw;
    }
    if (!strncmp(fmt, "S31_RX_NOISE_FAILURE ", sizeof("S31_RX_NOISE_FAILURE ")-1)) {
        va_list args;

        assert(analog_rx_case==RX_ANALOG_NOISE_READBACK && !analog_rx_noise_logs);
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),"noise-setup"));
        assert(!strcmp(va_arg(args,const char *),"readback"));
        assert(va_arg(args,unsigned)==2);
        assert(va_arg(args,u32)==0x20107c44);
        assert(va_arg(args,u32)==0x1356);
        assert(va_arg(args,u32)==0x1357);
        assert(va_arg(args,u32)==0x1356);
        assert(va_arg(args,u32)==0x1356);
        va_end(args);
        ++analog_rx_noise_logs;
    }
    if (!strncmp(fmt, "S31_RX_ANALOG_RESET_REQUIRED ", sizeof("S31_RX_ANALOG_RESET_REQUIRED ")-1)) {
        static const char *const stages[] = {
            [RX_ANALOG_OK]="final", [RX_ANALOG_BUSY]="pbus-rx-on",
            [RX_ANALOG_SIBLING]="pbus-rx-on", [RX_ANALOG_INVERSE]="pbus-rx-off",
            [RX_ANALOG_LATE]="observe", [RX_ANALOG_SKIP_NOISE]="final",
            [RX_ANALOG_NOISE_READBACK]="noise-setup",
        };
        static const unsigned commands[] = { 0, 12, 0, 4, 7, 7, 12, 7 };
        bool success=analog_rx_case==RX_ANALOG_OK || analog_rx_case==RX_ANALOG_SKIP_NOISE;
        va_list args;

        assert(analog_rx_case && !analog_rx_logs && !master_logs);
        if (p.worker_rx_dma)
            assert(dma_allocs == 1 && dma_frees == 0);
        va_start(args,fmt);
        assert(!strcmp(va_arg(args,const char *),success ? "restored" : "failed"));
        assert(!strcmp(va_arg(args,const char *),stages[analog_rx_case]));
        assert(va_arg(args,unsigned)==commands[analog_rx_case]);
        assert(va_arg(args,u32)==p.rx_pbus.latch);
        assert(va_arg(args,u32)==p.rx_pbus.mode);
        assert(va_arg(args,u32)==p.rx_pbus.status);
        assert(!strcmp(va_arg(args,const char *),
                       p.worker_rx_noise ? (success ? "verified" : "unverified") : "skipped"));
        va_end(args);
        ++analog_rx_logs;
    }
    if (!strncmp(fmt, "S31_RX_ACTIVE_RESET_REQUIRED ",
                 sizeof("S31_RX_ACTIVE_RESET_REQUIRED ")-1)) {
        static const struct {
            const char *stage;
            unsigned clocks, gates, edges, samples;
        } expected[] = {
            [ACTIVE_OK] = { "final", 2, 2, 2, 2 },
            [ACTIVE_ALREADY_ENABLED] = { "final", 2, 2, 2, 2 },
            [ACTIVE_CLOCK_READBACK] = { "clock-enable", 0, 0, 0, 0 },
            [ACTIVE_PULSE_READBACK] = { "agc-pulse", 1, 1, 0, 0 },
            [ACTIVE_TX_DRIFT] = { "agc-pulse", 1, 1, 1, 0 },
            [ACTIVE_GRANT] = { "observe", 1, 1, 2, 1 },
            [ACTIVE_LEASE] = { "observe", 1, 1, 2, 1 },
            [ACTIVE_PHASE] = { "observe", 1, 1, 2, 1 },
            [ACTIVE_RESTORE_READBACK] = { "clock-restore", 1, 2, 2, 2 },
        };
        bool success=active_case==ACTIVE_OK || active_case==ACTIVE_ALREADY_ENABLED;
        va_list args;

        assert((active_case || analog_rx_case) && rx_logs==1 && !active_logs && !master_logs);
        if (analog_rx_case) {
            assert(analog_rx_logs==1);
            ++active_logs;
            return;
        }
        va_start(args,fmt);
        assert(va_arg(args,u64)==r.session.lease.live.generation);
        assert(!strcmp(va_arg(args,const char *),success ? "restored" : "failed"));
        assert(!strcmp(va_arg(args,const char *),expected[active_case].stage));
        assert(va_arg(args,unsigned)==expected[active_case].clocks);
        assert(va_arg(args,unsigned)==expected[active_case].gates);
        assert(va_arg(args,unsigned)==expected[active_case].edges);
        assert(va_arg(args,unsigned)==expected[active_case].samples);
        assert(va_arg(args,u32)==(active_case==ACTIVE_ALREADY_ENABLED ? 0x92222345 : 0xb2222345));
        assert(va_arg(args,u32)==0x92222345);
        assert(va_arg(args,u32)==0x3256cf01);
        va_end(args);
        ++active_logs;
    }
    if (!strncmp(fmt, "S31_RX_BOOTSTRAP_RESET_REQUIRED ",
                 sizeof("S31_RX_BOOTSTRAP_RESET_REQUIRED ")-1)) {
        static const unsigned counts[][3] = {
            [RX_OK] = { 237, 79, 23 }, [RX_DATA_READBACK] = { 1, 0, 0 },
            [RX_CTRL_READBACK] = { 3, 1, 0 }, [RX_GRANT] = { 3, 1, 0 },
            [RX_DEADLINE] = { 3, 1, 0 }, [RX_FE_GUARD] = { 237, 79, 0 },
            [RX_BB_READBACK] = { 237, 79, 9 }, [RX_PULSE] = { 0, 0, 0 },
        };
        va_list args;

        assert(rx_case && sar2_logs==1 && !rx_logs && !master_logs);
        va_start(args,fmt);
        assert(va_arg(args,u64)==r.session.lease.live.generation);
        assert(!strcmp(va_arg(args,const char *),rx_case==RX_OK ? "prepared" : "failed"));
        (void)va_arg(args,const char *);
        for (unsigned i=0;i<3;i++)
            assert(va_arg(args,unsigned)==counts[rx_case][i]);
        va_end(args);
        ++rx_logs;
    }
    if (!strncmp(fmt, "S31_SAR2_XTAL_PREP_RESET_REQUIRED ",
                 sizeof("S31_SAR2_XTAL_PREP_RESET_REQUIRED ")-1)) {
        va_list args;

        assert(sar2_case && post_logs==1 && !sar2_logs && !master_logs);
        va_start(args,fmt);
        assert(va_arg(args,u64)==1);
        assert(!strcmp(va_arg(args,const char *),sar2_success() ? "prepared" : "failed"));
        (void)va_arg(args,const char *);
        if (sar2_success()) {
            assert(va_arg(args,int)==(sar2_case==SAR2_PROGRAM));
            assert(va_arg(args,int)==(sar2_case==SAR2_PROGRAM ? 0xa0 : 0xb7));
            assert(va_arg(args,int)==sar2_code);
            assert(va_arg(args,int)==(sar2_case==SAR2_PROGRAM ? 0x78 : 0));
            assert(va_arg(args,unsigned)==3);
            assert(va_arg(args,int)==0xd3);
            assert(va_arg(args,int)==0x20);
            assert(va_arg(args,int)==0x17);
        }
        va_end(args);
        ++sar2_logs;
    }
    if (!strncmp(fmt, "S31_POST_CAP_PREP_RESET_REQUIRED ",
                 sizeof("S31_POST_CAP_PREP_RESET_REQUIRED ")-1)) {
        va_list args;
        const char *stage = post_case==POST_OK ? "final" :
                            post_case==POST_BAD_FE ? "fe-dac" :
                            post_case==POST_BAD_RAM ? "ram-readback" : "ram-store";

        assert(post_case && cap_logs==1 && !post_logs && !master_logs);
        va_start(args,fmt);
        assert(va_arg(args,u64)==1);
        assert(!strcmp(va_arg(args,const char *),post_case==POST_OK ? "prepared" : "failed"));
        assert(!strcmp(va_arg(args,const char *),stage));
        assert(va_arg(args,unsigned)==post_writes);
        assert(va_arg(args,unsigned)==post_reads-(post_case==POST_BAD_RAM));
        va_end(args);
        ++post_logs;
    }
    if (!strncmp(fmt, "S31_RFPLL_CAP_TRANSFER_RESET_REQUIRED ",
                 sizeof("S31_RFPLL_CAP_TRANSFER_RESET_REQUIRED ")-1)) {
        va_list args;

        assert(p.worker_rfpll_cap && freq_logs==1 && !cap_logs && !master_logs);
        assert(freq_case==CAP_HIGH || freq_case==CAP_LOW);
        va_start(args,fmt);
        assert(va_arg(args,u64)==1);
        assert(va_arg(args,unsigned)==(freq_case==CAP_HIGH ? 0x199u : 0x99u));
        assert(va_arg(args,int)==(freq_case==CAP_LOW));
        va_end(args);
        ++cap_logs;
    }
    if (!strncmp(fmt, "S31_TSENS_CONTINUOUS_RESET_REQUIRED ",
                 sizeof("S31_TSENS_CONTINUOUS_RESET_REQUIRED ")-1)) {
        char line[512], outcome[16];
        unsigned count, baseline, low, high, changed, qualified, ready, edge;
        unsigned ctrl, clk, wake, int_ena, rate, samples[8];
        unsigned actual_low=255, actual_high=0, actual_changed=0, actual_qualified=0;
        unsigned actual_ready=0, actual_edge=0;
        long long elapsed;
        int end=0;
        va_list args;

        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(sscanf(line,
                      "S31_TSENS_CONTINUOUS_RESET_REQUIRED generation=1 outcome=%15s "
                      "count=%u baseline_raw=%x min=%x max=%x changed=%u qualified=%u "
                      "ready_high=%u ready_edge=%u elapsed_us=%lld ctrl=%x clk=%x wake=%x "
                      "int_ena=%x rate=%u samples=%x,%x,%x,%x,%x,%x,%x,%x%n",
                      outcome,&count,&baseline,&low,&high,&changed,&qualified,&ready,
                      &edge,&elapsed,&ctrl,&clk,&wake,&int_ena,&rate,&samples[0],&samples[1],
                      &samples[2],&samples[3],&samples[4],&samples[5],&samples[6],
                      &samples[7],&end)==23);
        assert(line[end]=='\n' && !line[end+1]);
        assert(count==8 && baseline==((freq_case==CAP_HIGH || freq_case==CAP_LEGACY_80) ? 0x80 : 0x5a) && elapsed>=7300 && elapsed<400000);
        assert(ctrl==0x00c18400 && clk==0x00800201 && wake==(measure_wake & ~BIT(29)));
        assert(int_ena==BIT(4) && rate==20);
        for (unsigned i=0;i<8;i++) {
            unsigned raw=samples[i] & 0xff;

            assert((samples[i] & ~0x1ffu)==ctrl);
            if (raw<actual_low)
                actual_low=raw;
            if (raw>actual_high)
                actual_high=raw;
            actual_changed+=raw!=baseline;
            actual_qualified+=raw!=baseline && raw && raw!=255;
            actual_ready+=!!(samples[i] & BIT(8));
            if (i && (samples[i] & BIT(8)) && !(samples[i-1] & BIT(8)))
                actual_edge=1;
        }
        assert(low==actual_low && high==actual_high && changed==actual_changed);
        assert(qualified==actual_qualified && ready==actual_ready && edge==actual_edge);
        bool active=measure_case==MEASURE_STABLE || measure_case==MEASURE_RAW_CHANGE ||
                    measure_case==MEASURE_READY_HIGH || measure_case==MEASURE_MASK_CLEAR ||
                    measure_case==MEASURE_OTHER_WAKE_CONFIG;
        assert(!strcmp(outcome,freq_case==CAP_HIGH ? "baseline-only" :
                      active ? "raw-active" : "inconclusive"));
        assert(ready==(measure_case==MEASURE_READY_HIGH ? 8 :
                      measure_case==MEASURE_RAW_CHANGE || measure_case==MEASURE_READY_BASELINE ? 4 : 0));
        assert(edge==(measure_case==MEASURE_RAW_CHANGE || measure_case==MEASURE_READY_BASELINE));
        if (measure_case==MEASURE_MIXED_EXTREME)
            assert(qualified==7 && high==255);
        if (measure_case==MEASURE_ONE_QUALIFIED)
            assert(qualified==1);
        ++measure_logs;
    }
    if (!strncmp(fmt, "S31_TSENS_DAC_RESET_REQUIRED ",
                 sizeof("S31_TSENS_DAC_RESET_REQUIRED ")-1)) {
        char line[256];
        va_list args;
        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(strstr(line,measure_case ? "old=2f result=2f changed=0 commands=1" :
                      tsens_case==TSENS_NOOP ?
                      "old=af result=af changed=0 commands=1" :
                      "old=a2 result=af changed=1 commands=3"));
        ++tsens_logs;
    }
    if (!strncmp(fmt, "S31_ANALOG_INVENTORY_RESET_REQUIRED ",
                 sizeof("S31_ANALOG_INVENTORY_RESET_REQUIRED ")-1)) {
        char line[256];
        va_list args;
        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(strstr(line,tsens_case ? "fe80c=0001c000 lpperi30=00000000 aon68=00000000" :
                      "fe80c=12340800 lpperi30=40000000 aon68=00000002"));
        assert(strstr(line,"cfg=0000ffed route=00000004"));
        ++analog_logs;
    }
    if (!strncmp(fmt, "S31_MASTER_TERMINAL_RESET_REQUIRED ", sizeof("S31_MASTER_TERMINAL_RESET_REQUIRED ")-1)) {
        char line[128];
        va_list args;

        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(strstr(line,p.worker_rfpll_freq && freq_case==FREQ_ANA_CLEAR ?
                      "ana18=2100e448" : "ana18=2900e448"));
        ++master_logs;
    }
    if (!strncmp(fmt, "S31_PWDET_FE_PARTIAL_RESET_REQUIRED ",
                 sizeof("S31_PWDET_FE_PARTIAL_RESET_REQUIRED ")-1))
        ++partial_logs;
    if (!strncmp(fmt, "S31_PWDET_FE_INVENTORY_RESET_REQUIRED ",
                 sizeof("S31_PWDET_FE_INVENTORY_RESET_REQUIRED ")-1)) {
        char line[256];
        va_list args;
        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(master_stores==2 && inventory_passes==2);
        assert(strstr(line,"fe808=00000000 fe810=11223344"));
        assert(strstr(line,"fe444=00000000 fe448=16100003 fe86c=00000000 fe894=00000000"));
        ++inventory_logs;
    }
    if (!strncmp(fmt,"modem-worker digital ADC verified ",sizeof("modem-worker digital ADC verified ")-1)) {
        assert(adc_stores==4 && adc_reads==12 && final_step==FINAL_OPS);
        assert(!p.worker_adc_digital_pending && !p.worker_powered_reg4_pending);
        ++adc_logs;
    }
    if (powered_case==POWERED_SHORT_PHASE &&
        !strncmp(fmt,"modem-worker REGI2C SW timing verified ",
                 sizeof("modem-worker REGI2C SW timing verified ")-1))
        now=p.runtime->deadline_ms-560;
    if (!strncmp(fmt,"modem-worker PBUS group verified ",sizeof("modem-worker PBUS group verified ")-1)) {
        char line[256];
        va_list args;
        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(strstr(line,"generation=1 peak=00000100/04020100 restored=1"));
        assert(pbus_stores==21 && pmu[0x184/4]==0xffff0000 && !p.worker_pbus_pending);
        ++group_logs;
    }
    if (!strncmp(fmt,"modem-worker pbus-read ",sizeof("modem-worker pbus-read ")-1)) {
        char line[256];
        va_list args;
        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        if (p.worker_pbus_inverse)
            assert(strstr(line,pbus_case==PBUS_PREFLIGHT ?
                          "fields=00000000/00000000/00000001/00000000/00000000" :
                          "fields=00000000/00000000/00000000/00000000/00000000"));
        else
            assert(strstr(line,"mode=3ff87fff config=06050400/110f0e07/16151412/1d1c1b17/2826251e/2d2c2b29 fields=00000000/00000100/04020100/00000000/00000000"));
        ++pbus_logs;
    }
    if (!strncmp(fmt,"modem-worker bbpll-reg4-powered ",
                 sizeof("modem-worker bbpll-reg4-powered ")-1)) {
        char line[128], data[16];
        va_list args;
        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        snprintf(data,sizeof(data),"data=%02x",powered_result>>16);
        assert(strstr(line,data));
        assert(powered_step==6 && final_step==FINAL_OPS && reg4_logs==1);
        assert(!p.worker_powered_reg4_pending && !p.worker_bias_m0_store_pending);
        assert(!pmu[0x184/4] && ana[0x1c/4]==0x2d && ana[0x20/4]==4);
        ++powered_logs;
    }
    if (!strncmp(fmt, "modem-worker bbpll-reg4 ", sizeof("modem-worker bbpll-reg4 ")-1)) {
        char line[128];
        va_list args;
        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        assert(strstr(line,"master=0 reads=2 data=a9"));
        assert(final_step==FINAL_OPS && final_success_logs==5 && reg4_reads==2);
        assert(!p.bbpll_route_attempted && ana[0]==p.bbpll_compare_latch[0] && ana[1]==p.bbpll_compare_latch[1]);
        assert(ana[0x1c/4]==0x2d && ana[0x20/4]==4);
        ++reg4_logs;
    }
    if (!strncmp(fmt, "modem-worker rf-final-bbpll ", sizeof("modem-worker rf-final-bbpll ")-1)) {
        assert(final_step==FINAL_OPS);
        if (final_success_logs && (final_case==FINAL_VARIATION || final_case==FINAL_SLOW_CHECKS)) {
            char line[256], value[32];
            va_list args;
            va_start(args,fmt);
            vsnprintf(line,sizeof(line),fmt,args);
            va_end(args);
            if (final_case==FINAL_VARIATION) {
                snprintf(value,sizeof(value),"actual=%08x",final_varied_results[final_success_logs-1]);
                assert(strstr(line,value));
            } else {
                assert(strstr(line,"pre/poll/post_us=10200/260/10200"));
            }
        }
        ++final_success_logs;
    }
}

static void mock_dev_err(const char *fmt, ...)
{
    if (!strncmp(fmt,"modem-worker RFPLL ANA ",sizeof("modem-worker RFPLL ANA ")-1)) {
        char line[256];
        va_list args;

        va_start(args,fmt);
        vsnprintf(line,sizeof(line),fmt,args);
        va_end(args);
        ++freq_ana_fault_logs;
        if (freq_case==FREQ_ANA_REASSERT) {
            assert(strstr(line,"phase=restart-bit5-set boundary=busy-poll cmd=01280062"));
            assert(strstr(line,"fault=bit27-reasserted observed=2900e448 expected=2100e448 verified=2100e448"));
        }
        if (freq_case==FREQ_ANA_WRONG_BYTE)
            assert(strstr(line,"cmd=00000062 fault=byte-readback byte=28 expected=08 observed=2100e448 verified=2900e448"));
    }
    if (!strncmp(fmt, "modem-worker rf-final-bbpll ", sizeof("modem-worker rf-final-bbpll ")-1)) {
        va_list args;
        assert(!final_diagnostic[0]);
        va_start(args,fmt);
        vsnprintf(final_diagnostic,sizeof(final_diagnostic),fmt,args);
        va_end(args);
    }
}
static u32 final_result;
static enum rf_fault rf_fault;
static unsigned rf_stores, rf_reads, rf_off_wait;
static bool rf_dwelled, rf_selector_restored;
enum observe_case {
    OBS_DISABLED, OBS_IDLE, OBS_UNSTABLE, OBS_UNAVAILABLE, OBS_BUSY, OBS_TRIGGER,
    OBS_PHASE, OBS_WINDOW, OBS_SESSION, OBS_GRANT, OBS_POWER, OBS_CLOCK,
    OBS_OFF, OBS_INVERSE, OBS_BAD_SDM, OBS_ADMISSION,
    OBS_PBUS_OK, OBS_PBUS_UNSTABLE, OBS_PBUS_UNAVAILABLE, OBS_PBUS_GRANT, OBS_PBUS_PHASE, OBS_CASE_COUNT
};
static enum observe_case observation_case;
static unsigned observation_reads, pbus_reads;
static const unsigned pbus_offsets[]={0x854,0x858,0x85c,0x860,0x864,0x868,0x88c,0x894,0x898,0x89c,0x8a0,0x8a4};
static const u32 pbus_words[]={0x06050400,0x110f0e07,0x16151412,0x1d1c1b17,0x2826251e,0x2d2c2b29,0x3ff87fff,0,0x100,0x04020100,0,0};

static u32 slave[2];
static int s31_prepared_ana_sample(struct s31_prepared_bench *x,u32 *sample);
static u32 bb_write_mask=U32_MAX;
typedef u64 ktime_t;
static ktime_t ktime_get(void){return now_us + (policy_started && policy_case==POLICY_LOCAL ? 1000001 : 0);}
static ktime_t ktime_add_us(ktime_t t,u64 us){return t+us;}
static ktime_t ktime_add_ms(ktime_t t,u64 ms){return t+ms*1000;}
static s64 ktime_sub(ktime_t a,ktime_t b){return ((s64)a-(s64)b)*1000;}
static s64 ktime_us_delta(ktime_t later,ktime_t earlier){return (s64)later-(s64)earlier;}
static s64 ktime_to_ms(ktime_t t){return (s64)t / 1000;}
static int ktime_compare(ktime_t a,ktime_t b){return (a>b)-(a<b);}
static bool ktime_before(ktime_t a,ktime_t b){return a<b;}
static bool cpu_online(unsigned cpu){return cpu==0 || (measure_case!=MEASURE_HART && !rc_hart_lost);}
static bool capable(int cap) {return cap==CAP_SYS_RAWIO && privileged;}
static struct pid *task_tgid(struct pid *task) {return task;}
static void mutex_lock(int *m){assert(!*m);*m=1;}
static void mutex_unlock(int *m){assert(*m);*m=0;}
static int copy_from_user(void *d,void *s,unsigned long n){if(!s)return 1;memcpy(d,s,n);return 0;}
static int copy_to_user(void *d,void *s,unsigned long n){if(!d)return 1;memcpy(d,s,n);return 0;}
static u64 s31_runtime_now_ms(struct s31_prepared_bench *x)
{assert(x==&p);if(++now_calls==expire_at)now=r.deadline_ms;return d75_case ? now_us/1000 : now;}
#define S31_PREP_CLK1 0
""" + prepared_clk1 + r"""
static int s31_cal_check(const struct s31_cal_lease *lease, struct s31_cal_handle handle)
{
    return lease->live.owner==handle.owner && lease->live.generation==handle.generation ? 0 : -ESTALE;
}

#define S31_PREP_LP 1
static int s31_prepared_check_policy(struct s31_prepared_journal *journal, u32 gate)
{
    assert(d75_case && journal==&p.journal && s31_icg_bench_lock);
    return b.granted && b.runtime_owner==&p && !s31_icg_bench_fault &&
           (gate==U32_MAX || lp[6]==gate) && lp[8]==journal->expected[S31_PREP_LP] &&
           sys[S31_MODEM_CLK_CONF1/4]==s31_prepared_clk1(&p);
}
static int s31_prepared_check_hw(struct s31_prepared_journal *journal)
{
    return !p.d73_uncertain &&
           s31_prepared_check_policy(journal, BIT(2) |
                                     (p.mac_rx_wifipwr_on ? BIT(0) : 0) |
                                     (p.mac_rx_d73_coex_on ? BIT(1) : 0));
}
static int s31_runtime_clock_grant(void *ctx)
{
    assert(ctx==&p);
    return !grant_lost;
}
""" + source[source.index("static int s31_runtime_clock_check("):
             source.index("static int s31_runtime_clock_quiet(")] + r"""
static int s31_runtime_verify(struct s31_runtime *x)
{
    assert(x==&r);
    ++checks;
    if (d75_case && (r.session.lease.phase!=S31_CAL_PREPARED ||
        s31_cal_check(&r.session.lease, r.session.handle) || !p.journal.check(&p.journal)))
        return -EIO;
    if (clock_active && (s31_prepared_clk1(&p)==U32_MAX ||
        sys[S31_MODEM_CLK_CONF1/4]!=s31_prepared_clk1(&p)))
        return -EIO;
    if (freq_case==FREQ_FINAL_RESERVE && p.freq_ana_phase &&
        !strcmp(p.freq_ana_phase,"sdm-readback") && !freq_ana_samples++)
        now_us+=7500000;
    if (p.worker_pbus_group) {
        if (group_case==GROUP_MID_SHORT && ana_commands==14)
            now=r.deadline_ms-800;
        if (p.worker_bbpll_reg4 && reg4_case==REG4_SHORT_GROUP && ana_commands==14)
            now=r.deadline_ms-1025;
        if (group_case>=GROUP_GRANT && group_case<GROUP_DEADLINE &&
            checks==group_store_checks[group_case-GROUP_GRANT])
            grant_lost=true;
        if (group_case>=GROUP_DEADLINE &&
            checks==group_store_checks[group_case-GROUP_DEADLINE])
            now_us+=400000;
        if (group_case==GROUP_PRESTORE_SHORT && checks==group_store_checks[0])
            now=r.deadline_ms-799;
    }
    if (p.worker_pbus_inverse && pbus_case>=PBUS_STORE_GRANT &&
        pbus_case<PBUS_STORE_DEADLINE && checks==pbus_store_checks[pbus_case-PBUS_STORE_GRANT])
        grant_lost=true;
    if (p.worker_pbus_inverse && pbus_case>=PBUS_STORE_DEADLINE &&
        checks==pbus_store_checks[pbus_case-PBUS_STORE_DEADLINE] && !pbus_deadline_injected) {
        pbus_deadline_injected=true;
        now_us+=200000;
    }
    return checks==bad_check||grant_lost?-EIO:0;
}
static int s31_prepared_session_verify(struct s31_prepared_session *session)
{assert(session==&r.session);return s31_runtime_verify(&r);}
#define s31_cal_fault(lease) ((lease)->phase = S31_CAL_QUARANTINED)
static void s31_runtime_latch(struct s31_prepared_bench *x)
{assert(x==&p);s31_cal_fault(&r.session.lease);s31_icg_bench_fault=true;}
static int s31_start_hold_locked(struct s31_prepared_bench *x)
{assert(x==&p);r.session.lease.phase=S31_CAL_PREPARED;r.session.lease.live.generation=1;r.deadline_ms=1000;return 0;}
static void inventory_fault(unsigned fault)
{
    switch (fault) {
    case INVENTORY_ENTRY_GRANT:
    case INVENTORY_MID_GRANT:
    case INVENTORY_EXIT_GRANT: grant_lost=true; break;
    case INVENTORY_ENTRY_CLOCK:
    case INVENTORY_MID_CLOCK:
    case INVENTORY_EXIT_CLOCK: pmu[0x1c8/4]^=BIT(28); break;
    case INVENTORY_ENTRY_TXRX:
    case INVENTORY_MID_TXRX:
    case INVENTORY_EXIT_TXRX: sys[0x18/4]=1; break;
    case INVENTORY_MID_FREQ:
    case INVENTORY_EXIT_FREQ: fe[0x1c/4]^=BIT(31); break;
    case INVENTORY_MID_LEASE:
    case INVENTORY_EXIT_LEASE: now=r.deadline_ms; break;
    case INVENTORY_MID_DEADLINE:
    case INVENTORY_EXIT_DEADLINE: now_us+=101000; break;
    }
}

static int regmap_read(void *map, unsigned offset, u32 *value)
{
    if (d75_case && map==b.hp && (offset==0x114 || offset==0x118)) {
        *value=offset==0x114 ? 0x921 : 0x11;
        return 0;
    }
    if (d75_case && map==b.lp_aon && (offset==0 || offset==4)) {
        *value=offset==0 ? 0x04000000 : 0;
        return 0;
    }
    assert(map==&aon && offset==0x68 && partial_stores==13 && partial_passes==28);
    ++analog_reads;
    *value=aon^(analog_case==ANALOG_AON_DRIFT && analog_reads==2);
    if (analog_case==ANALOG_GRANT)
        grant_lost=true;
    if (analog_case==ANALOG_DEADLINE)
        now_us+=400001;
    if (analog_case==ANALOG_LEASE)
        now=r.deadline_ms;
    return analog_case==ANALOG_AON_ERROR ? -EIO : 0;
}

static void *kcalloc(size_t count, size_t size, int flags)
{
    assert(flags==GFP_KERNEL && base_case);
    return calloc(count,size);
}

static void kfree(void *p)
{
    free(p);
}

static void dma_rmb(void)
{
    if (window_active()) {
        if (window_stores==2 && ++window_reads==2) {
            if (window_case==WIN_UNSTABLE_DESC)
                dma_block[3]^=BIT(7);
            if (window_case==WIN_UNSTABLE_DATA)
                dma_block[S31_RX_DMA_DESC_BYTES]^=1;
        }
        return;
    }
    if (enable_started) {
        ++enable_rmbs;
        if ((enable_case==ENABLE_DESC_BEFORE && !enable_stores) ||
            (enable_case==ENABLE_DESC_ACTIVE && enable_stores==1) ||
            ((enable_case==ENABLE_DESC_AFTER || iso_case==ISO_DESC_AFTER) && enable_stores==2))
            dma_block[S31_RX_DMA_DESC_BYTES-1]^=1;
        return;
    }
    if (reload_case && joint_summary) {
        ++reload_rmbs;
        if (reload_case==RELOAD_DESC_DRIFT && reload_stores==4)
            dma_block[S31_RX_DMA_DESC_BYTES-1]^=1;
        return;
    }
    unsigned stage=++base_rmbs;

    assert(base_case && dma_allocs==1 && !dma_frees && stage<=4);
    if (base_case==BASE_DESC_PRE+stage-1)
        dma_block[S31_RX_DMA_DESC_BYTES-1]^=1;
    if (stage==3 && base_case==BASE_GRANT_BEFORE_INVERSE)
        grant_lost=true;
    if (stage==3 && base_case==BASE_TIME_BEFORE_INVERSE)
        now_us+=(u64)S31_MAC_CLOCK_MS*1000+1;
}

static void dma_wmb(void)
{
    if (window_active()) {
        assert(!window_wmbs++ && !window_stores && window_analog==20);
        if (window_case==WIN_PRE_GRANT)
            grant_lost=true;
        if (window_case==WIN_PRE_TIME)
            now_us+=4000001;
        return;
    }
    if (enable_started) {
        assert(!enable_stores && !enable_wmbs++ && enable_words==4 && enable_rmbs==2);
        return;
    }
    if (reload_case && joint_summary) {
        assert((reload_stores==2 || reload_stores==3) && reload_store_logs==reload_stores+1);
        ++reload_wmbs;
        return;
    }
    assert(base_case && base_rmbs==1 && !base_stores && !base_wmbs++);
    if (base_case==BASE_GRANT_PRE)
        grant_lost=true;
    if (base_case==BASE_TIME_PRE)
        now=r.deadline_ms;
}
static bool joint_active(void)
{
    return joint_case && p.mac_clock_attempted==2 && p.mac_on_base_verified==2;
}

static u32 readl(void *addr)
{
    if (d78_case==D78_PREPIN && d78_mapped && addr==sys+0x14/4)
        return U32_MAX;
    if (d75_case && window_active()) {
        ++now_us;
        if (addr==sys+0x18/4 && d75_case==D75_SPLIT_SET && d75_bb_stores==1) {
            if (d75_saw_split)
                return 0;
            d75_saw_split=true;
        }
        if (addr==d75_timg+0x6c/4)
            return ((240 + d75_timg_reads++) << 7) | 1;
        if (addr==&d75_mpdu) {
            assert(sys[0x18/4]==2 && mac_regs[0]==model_window_active_ctrl() && !d75_mpdu_reads++);
            assert(d75_mpdu_mapped && (!d78_case || d78_mapped) && !d78_reads);
            if (d78_case==D78_MPDU_CUTOFF)
                now_us+=125000;
            return d78_case==D78_MPDU_ONES ? U32_MAX : d75_mpdu;
        }
        if (addr==&d78_brx) {
            assert(d78_mapped && d75_mpdu_reads==1 && !d78_reads++);
            assert(sys[0x18/4]==2 && mac_regs[0]==model_window_active_ctrl());
            if (d78_case==D78_BRX_CUTOFF)
                now_us+=125000;
            return d78_case==D78_BRX_ONES ? U32_MAX : 8;
        }
        for (unsigned i=0;i<ARRAY_SIZE(d75_timg);i++)
            if (addr==d75_timg+i)
                return d75_timg[i];
        if (addr==d75_access_words || addr==d75_access_words+1 || addr==d75_access_words+2 ||
            addr==sys+1 || addr==sys+3 || addr==pmu+0xd0/4 ||
            addr==lp+3 || addr==lp+6 || addr==lp+7 || addr==lp+8)
            return *(u32 *)addr;
    }
    if (window_active()) {
        if (addr==survey_regs+2 && sniffer_case) {
            if (sniffer_stores && ++sniffer_reads==2 &&
                sniffer_case==SNIFF_SECOND+sniffer_stores-1)
                return survey_regs[2]^1;
            return survey_regs[2];
        }
        for (unsigned i=0;i<ARRAY_SIZE(iso_regs);i++)
            if (addr==&iso_regs[i])
                return iso_regs[i];
        if (addr==reload_regs)
            return reload_regs[0];
        if (addr==reload_regs+1)
            return window_hold && window_case==WIN_FORMAT ? 0x00280101 : reload_regs[1];
        if (addr==mac_regs+2 && window_stores==2 && window_case==WIN_UNSTABLE_CURSOR)
            return mac_regs[2] ^ (++window_reads%2);
    }
    for (unsigned i=0;i<ARRAY_SIZE(iso_regs);i++) {
        if (addr!=&iso_regs[i])
            continue;
        unsigned pass=iso_reads%2;

        assert(iso_case && iso_reads<iso_results[iso_case].reads);
        assert(enable_stores==iso_reads/(2*ARRAY_SIZE(iso_regs)));
        assert(i==iso_reads/2%ARRAY_SIZE(iso_regs));
        assert(iso_claims==ARRAY_SIZE(iso_regs) && iso_maps==iso_claims);
        assert(enable_words==4*(enable_stores+1) && enable_rmbs==2*enable_stores);
        assert(!grant_lost && !dma_frees && clock_stores==2);
        assert(fe[0x890/4]==0x00800a50 && sys[0x14/4]==0x001be7ff);
        assert(mac_regs[1]==MAC_D51_BASE);
        if (++iso_reads==7) {
            if (iso_case==ISO_GRANT)
                grant_lost=true;
            if (iso_case==ISO_DEADLINE)
                now_us+=3000001;
            if (iso_case==ISO_LATE_OK)
                now_us+=2000001;
        }
        if (window_case)
            iso_regs[i]=iso_value(i,enable_stores,pass);
        return iso_value(i,enable_stores,pass);
    }
    if (enable_started) {
        if (addr==mac_regs && !enable_stores && enable_case==ENABLE_PRE_CTRL)
            return mac_regs[0]^BIT(27);
        if (enable_stores==1) {
            if (addr==mac_regs+2 && enable_case==ENABLE_CURSOR_ONES)
                return U32_MAX;
            if (addr==mac_regs+2 && enable_case==ENABLE_CURSOR_UNSTABLE &&
                ++enable_cursor_reads==4)
                return mac_regs[2]^1;
            if (addr==fe+0x890/4 && enable_case==ENABLE_FE)
                return fe[0x890/4]^BIT(10);
            if (addr==clock_mac_regs && enable_case==ENABLE_QUEUE)
                return clock_mac_regs[0]^1;
        }
    }
    for (unsigned i=0;i<ARRAY_SIZE(state_regs);i++) {
        if (addr!=&state_regs[i])
            continue;
        assert(state_case && !state_stopped && !grant_lost && joint_active());
        assert(state_maps==6 && state_claims==6 && sys[0x14/4]==0x001be7ff);
        assert(state_reads<48 && i==state_reads/2%6 && joint_checks==state_reads/12+1);
        if (!(state_reads%2))
            assert(joint_event_reads>state_event_reads);
        unsigned read=state_reads++;
        if (state_case>=STATE_FAULT && read/2==state_target()/2) {
            switch (state_fault()) {
            case STATE_UNSTABLE:
                state_stopped=read%2;
                return state_value(i)^(read%2);
            case STATE_ONES:
                state_stopped=read%2;
                return U32_MAX;
            case STATE_GRANT:
                grant_lost=state_stopped=true;
                break;
            case STATE_DEADLINE:
                now_us+=4000000;
                state_stopped=true;
                break;
            default:
                assert(false);
            }
        }
        return state_value(i);
    }
    if (reload_case && joint_summary && state_logs==24) {
        for (unsigned i=0;i<ARRAY_SIZE(reload_regs);i++) {
            if (addr!=&reload_regs[i])
                continue;
            unsigned read=++reload_format_reads;
            u32 value=i ? 0x12340000 : 0x12345600;

            assert(reload_maps==2 && reload_claims==2 && !grant_lost);
            if (reload_prep()) {
                value=i ? 0x00280100 : prep_attempts ? reload_regs[0] : 0x1000000c;
                if (enable_case && reload_rmbs==22 && ++enable_post_reload_reads==4) {
                    enable_started=true;
                    if (enable_case==ENABLE_LEASE_SPLIT)
                        now_us+=1500000;
                }
                if (enable_started && enable_stores==1 && !i && enable_case==ENABLE_FORMAT)
                    return value^BIT(16);
                if (reload_case==RELOAD_PREP_BASELINE && !i)
                    return value^1;
                if (reload_case==RELOAD_PREP_CSI && i)
                    return value^BIT(23);
                if (reload_case==RELOAD_PREP_UNSTABLE && read==2)
                    return value^1;
                if (reload_case==RELOAD_PREP_BEFORE && reload_stores==2 &&
                    reload_rmbs==10 && !prep_attempts && !i)
                    return value^BIT(16);
                if (reload_case==RELOAD_PREP_PAIR && prep_attempts && !i && read%4==2)
                    return value^BIT(16);
                return value;
            }
            if (reload_case==RELOAD_FORMAT && !i)
                return value|1;
            if (reload_case==RELOAD_CSI && i)
                return value|BIT(23);
            if ((reload_case==RELOAD_UNSTABLE && read==2) ||
                (reload_case==RELOAD_BEFORE && read==5))
                return value^BIT(16);
            if (reload_case==RELOAD_ONES && i)
                return U32_MAX;
            return value;
        }
        if (reload_stores==4 && addr==mac_regs) {
            if (++reload_ctrl_reads==3 && reload_case!=RELOAD_STUCK)
                mac_regs[0]&=~BIT(0);
        }
        if (reload_stores==4 && addr==mac_regs+2) {
            if (reload_case==RELOAD_RAW_ONES)
                return U32_MAX;
            if (reload_case==RELOAD_RAW_UNSTABLE && reload_word_logs==3)
                return *(u32 *)addr ^ (++reload_raw_reads%2);
        }
    }
    if (joint_active() && addr==mac_regs+7 && ++joint_event_reads==22 && !state_case) {
        /* D59 silicon: the complete pre-trigger guard may exceed 10 ms. */
        assert(joint_stores==3 && p.rx_pbus.commands==0);
        now_us+=12000;
    }
    if (joint_active()) {
        for (unsigned i=0;i<ARRAY_SIZE(survey_addrs);i++) {
            u32 *word=i<ARRAY_SIZE(survey_regs) ? &survey_regs[i] : &mac_regs[6];
            if (addr==word) {
                assert(!grant_lost && now<r.deadline_ms && sys[0x14/4]==0x001be7ff);
                return base_survey_expected[i];
            }
        }
        for (unsigned i=0;i<18;i++) {
            u32 *word=i<4 ? &mac_regs[i] : &clock_mac_regs[i-4];
            if (addr==word) {
                assert(!grant_lost && now<r.deadline_ms && sys[0x14/4]==0x001be7ff);
                return i==10 ? 0 : *word;
            }
        }
    }
    if (clock_active) {
        unsigned phase=p.mac_clock_attempted;

        if (addr==sys+S31_MODEM_CLK_CONF1/4) {
            unsigned read=++clock_reads[phase];

            if (phase && clock_case==CLOCK_SECOND+phase-1 && read==2)
                return U32_MAX;
            return sys[S31_MODEM_CLK_CONF1/4];
        }
        if (base_case && phase==2 && survey_reads==2*ARRAY_SIZE(survey_addrs)) {
            if (addr==mac_regs+4)
                return (base_case==BASE_WINDOW ||
                        (base_case==BASE_FORWARD_WINDOW && base_stores==1)) ? 0xfffff : mac_regs[4];
            if (addr==mac_regs+5 || addr==mac_regs+7)
                return *(u32 *)addr + (addr==mac_regs+7 && base_case==BASE_EVENT);
            if (addr==mac_regs+1) {
                if (!base_stores && base_case==BASE_INITIAL &&
                    clock_observed[phase][1]==2)
                    return 0;
                if (base_stores && base_case==BASE_FORWARD_UNSTABLE &&
                    clock_observed[phase][1]==4) {
                    ++clock_observed[phase][1];
                    return MAC_D51_BASE;
                }
            }
        }
        for (unsigned i=0;i<ARRAY_SIZE(survey_addrs);i++) {
            u32 *word=i<ARRAY_SIZE(survey_regs) ? &survey_regs[i] : &mac_regs[6];
            if (addr!=word)
                continue;
            if (base_case && survey_reads==2*ARRAY_SIZE(survey_addrs))
                return base_survey_expected[i];
            assert(survey_enabled() && !grant_lost && phase==2 &&
                   clock_maps==clock_claim_count() && i==survey_reads/2);
            ++survey_reads;
            if (clock_case==CLOCK_SURVEY_GRANT)
                grant_lost=true;
            if (clock_case==CLOCK_SURVEY_ONES && i==0)
                return U32_MAX;
            if (base_case)
                return base_survey_expected[i]+(base_case==BASE_SURVEY && i==2);
            return (i<ARRAY_SIZE(survey_regs) ? 0x2f000000u+i : *word)+
                   (clock_case==CLOCK_SURVEY_UNSTABLE && survey_reads==2);
        }
        for (unsigned i=0;i<18;i++) {
            u32 *word=i<4 ? &mac_regs[i] : &clock_mac_regs[i-4];

            if (addr!=word)
                continue;
            assert(!grant_lost && clock_maps==clock_claim_count() && mac_maps==3);
            ++clock_observed[phase][i];
            if (clock_case==CLOCK_PRE+phase && i==17 && clock_observed[phase][i]==2)
                grant_lost=true;
            if (base_case && i==17 &&
                ((base_case==BASE_FORWARD_STATUS && phase==2 && base_stores==1) ||
                 (base_case==BASE_STAGE3_BAD && phase==3)))
                return 1;
            if (clock_case==CLOCK_BASELINE && i==17 && !phase)
                return 1;
            if (clock_case==CLOCK_DRIFT+phase-1 && phase && i==17)
                return 1;
            if (i==10 && phase>=2) {
                if (clock_case==CLOCK_CAC_STATIC)
                    return 0xe000;
                if (clock_case==CLOCK_CAC || clock_case==CLOCK_SURVEY_CAC)
                    return phase==2 ? 0xe001 : 0xe000;
                if (clock_case==CLOCK_CAC_REBOUND && phase==3)
                    return 0xe000;
                if (clock_case==CLOCK_CAC_UNSTABLE && phase==2 && clock_observed[phase][i]==2)
                    return 0xe000;
                return 0;
            }
            return *word;
        }
    }
    if (policy_started && addr==sys+0x14/4 && policy_case>=POLICY_GUARD &&
        policy_reads==policy_case-POLICY_GUARD &&
        (!response_phase || response_case<RESPONSE_GRANT))
        return sys[0x14/4] | BIT(9);
    if (addr==&policy_reg) {
        assert(policy_claimed && policy_mapped && policy_reads/2==policy_next);
        assert(policy_ctrl_reads==2*(policy_reads+1) && mac_stores==7);
        assert(mac_regs[0]==MAC_DISABLED_CTRL && mac_regs[1]==MAC_ORIGINAL_BASE);
        ++policy_reads;
        if (response_phase && policy_reads==1) {
            if (response_case==RESPONSE_GRANT)
                grant_lost=true;
            if (response_case==RESPONSE_EXPIRED)
                now=r.deadline_ms;
        }
        if (policy_case==POLICY_ONES && policy_next==(tx_phase ? 1 : 0))
            return U32_MAX;
        return policy_value(policy_next) ^
               (policy_case==POLICY_UNSTABLE && policy_reads==(tx_phase ? 4 : 2));
    }
    for (unsigned i=0;i<ARRAY_SIZE(mac_regs);i++) {
        if (addr!=&mac_regs[i])
            continue;
        assert(mac_case && mac_maps==3 && !grant_lost && dma_allocs==1 && !dma_frees);
        assert(!p.rx_pbus.active && !p.worker_rx_clock_on && analog_rx_logs==1);
        assert(sys[0x14/4]==0x003be5ff && !sys[0x10/4] && !sys[0x18/4]);
        assert(fe[0x890/4]==0x00800a50);
        if (policy_started) {
            assert(i==0 && mac_reads==60);
            ++policy_ctrl_reads;
            return policy_case==POLICY_RX_ENABLED ? MAC_ORIGINAL_CTRL : mac_regs[i];
        }
        static const unsigned pairs[] = {
            0, 1, 2, 3, 4, 5, 6, 7, /* Baseline */
            0, 0,                     /* Before and after disable */
            0, 4, 0, 5, 0, 6,        /* Window preparation */
            1, 0, 1, 6, 0, 1, 0,     /* Base, fresh window, and inverse */
            0, 6, 0, 5, 0, 4, 0,     /* Window inverse and final control */
        };
        assert(mac_reads/2<ARRAY_SIZE(pairs) && i==pairs[mac_reads/2]);
        ++mac_reads;
        if (((mac_case==MAC_MISMATCH || mac_case==MAC_D51_UNSTABLE) &&
             i==1 && mac_reads==38) ||
            (mac_case==MAC_DISABLE_MISMATCH && i==0 && mac_reads==20))
            return mac_regs[i]^4;
        if (mac_case==MAC_WINDOW_READBACK && i==4 && mac_reads==24)
            return mac_regs[i]&~BIT(19);
        if ((mac_case==MAC_D51_WINDOW || mac_case==MAC_EXACT_WINDOW) && i==6 && mac_reads>=39)
            return 0x2e000000;
        if (mac_case==MAC_D51_GUARD && mac_reads==46)
            grant_lost=true;
        return mac_regs[i];
    }
    if (analog_rx_case && rx_logs) {
        if (addr==fe+0x890/4 && analog_rx_busy) {
            if (analog_rx_case==RX_ANALOG_BUSY || --analog_rx_busy)
                return fe[0x890/4] | BIT(31);
        }
        if (addr==rx_agc+0x50/4)
            return 0x300;
        if (addr==rx_agc+0x6c/4)
            return p.worker_rx_clock_on ? 0x5000 : 0x4000;
        if (addr==rx_agc+0x18/4 || addr==rx_noise || addr==rx_noise+1)
            assert(p.worker_rx_noise);
        if (addr==rx_agc+0x18/4 || addr==rx_agc+0x30/4 || addr==rx_agc+0x2c/4 ||
            addr==rx_noise || addr==rx_noise+1)
            return *(u32 *)addr;
    }
    if (active_case && rx_logs) {
        if (addr==&fe[0x890/4] &&
            ((active_case==ACTIVE_CLOCK_READBACK && active_stores==1) ||
             (active_case==ACTIVE_RESTORE_READBACK && active_stores==6)))
            return fe[0x890/4] ^ BIT(14);
        if (addr==&rx_agc[0x30/4])
            return rx_agc[0x30/4];
        if (addr==&rx_agc[0x2c/4] && active_case==ACTIVE_PULSE_READBACK && active_stores==3)
            return rx_agc[0x2c/4] ^ BIT(23);
    }
    if (p.worker_rx_bootstrap) {
        if (addr==&fe[0x844/4])
            return fe[0x844/4] ^ (rx_case==RX_CTRL_READBACK && rx_stores==4 ? BIT(24) : 0);
        for (unsigned i=0;i<3;i++)
            if (addr==&fe[0x848/4+i])
                return fe[0x848/4+i] ^ (rx_case==RX_DATA_READBACK && rx_stores==2);
        for (unsigned i=0;i<ARRAY_SIZE(rx_registers);i++)
            if (addr==rx_registers[i].addr)
                return *rx_registers[i].addr ^
                       (rx_case==RX_BB_READBACK && rx_stores==326);
    }
    if (p.worker_post_cap) {
        for (unsigned i=0;i<ARRAY_SIZE(post_ram);i++) {
            if (addr!=&post_ram[i])
                continue;
            assert(post_writes==45 && !post_fe_writes && i==post_reads++);
            return post_ram[i] ^ (post_case==POST_BAD_RAM && i==20);
        }
        if (addr==&post_fe[0] || addr==&post_fe[1]) {
            assert(post_reads==45);
            return *(u32 *)addr;
        }
    }

if (addr==&measure_ctrl || addr==&measure_clk || addr==&measure_int ||
    addr==&measure_wake || addr==&measure_rate) {
    unsigned read=measure_bank_reads++;

    if (measure_case==MEASURE_BANK_GRANT+read)
        grant_lost=true;
}
if (addr==&measure_ctrl) {
    unsigned reads=++measure_reads, raw=0x77, status=0;
    unsigned sample;

    assert(measure_case && measure_stores>=4 && model_tsens_clk==BIT(30));
    if (measure_case==MEASURE_POWERED)
        return measure_ctrl | BIT(22);
    if (measure_case==MEASURE_READ_DRIFT && reads==2)
        return measure_ctrl ^ BIT(12);
    if (!measure_sleeps)
        return measure_ctrl;
    if (rc_case && measure_logs)
        return measure_ctrl;
    assert(measure_samples<measure_sleeps);
    assert(!grant_lost || measure_case>=MEASURE_BANK_GRANT);
    sample=measure_samples++;
    if (measure_case==MEASURE_POST_READ+sample)
        grant_lost=true;
    if (measure_case==MEASURE_BASELINE || measure_case==MEASURE_READY_BASELINE ||
        (measure_case==MEASURE_ONE_QUALIFIED && sample))
        raw=(freq_case==CAP_HIGH || freq_case==CAP_LEGACY_80) ? 0x80 : 0x5a;
    if (freq_case==CAP_TSENS_BUS && sample==3)
        return U32_MAX;
    if (measure_case==MEASURE_RAW_CHANGE)
        raw+=sample%2;
    if (measure_case==MEASURE_READY_HIGH ||
        ((measure_case==MEASURE_RAW_CHANGE || measure_case==MEASURE_READY_BASELINE) && sample>=4))
        status=BIT(8);
    if (measure_case==MEASURE_EXTREME)
        raw=sample%2 ? 0xff : 0;
    if (measure_case==MEASURE_MIXED_EXTREME && sample==7)
        raw=0xff;
    return (measure_ctrl & ~0x1ffu) | status | raw;
}
if (addr==&measure_clk || addr==&measure_int || addr==&measure_wake ||
    addr==&measure_rate) {
    if (addr==&measure_rate && measure_case==MEASURE_RATE_DRIFT && measure_sleeps==3)
        return measure_rate+1;
    if (addr==&measure_int && measure_case==MEASURE_MASK_DRIFT && measure_sleeps==3)
        return measure_int | BIT(0);
    if (addr==&measure_wake && measure_case==MEASURE_OTHER_WAKE_CONFIG && measure_sleeps%2)
        return measure_wake ^ BIT(29);
    return *(u32 *)addr;
}
if (addr==ana+0x18/4 &&
    ((freq_case==FREQ_ANA_SPLIT && freq_commands==FREQ_CLEAR_INDEX+1) ||
     (freq_case==FREQ_SET_SPLIT && freq_commands==FREQ_SET_INDEX+1)) &&
    !freq_ana_samples++)
    return ana[0x18/4]^BIT(27);
if (freq_busy && addr==ana+1) {
    freq_busy=false;
    if (freq_commands==1 && freq_case==FREQ_ROUTE)
        ana[S31_ANA_CONF2/4]^=BIT(7);
    if (freq_commands==1 && freq_case==FREQ_BUSY_LATE)
        now_us+=10000;
    return ana[1] | S31_ANA_BUSY;
}
if (rfpll_busy && addr==ana+1) {
    rfpll_busy=false;
    if (rfpll_commands==1) {
        switch (rfpll_case) {
        case RFPLL_ROUTE_DRIFT: ana[S31_ANA_CONF2/4]^=BIT(7); break;
        case RFPLL_ANA_DRIFT: ana[0x18/4]=0x2100e448; break;
        case RFPLL_SELECTOR_DRIFT: ana[S31_ANA_CONF1/4]^=BIT(2); break;
        case RFPLL_SIBLING_DRIFT: ana[0]^=1; break;
        case RFPLL_GRANT: grant_lost=true; break;
        case RFPLL_OWNER: s31_owner_dev=NULL; break;
        case RFPLL_TSENS: measure_ctrl^=BIT(22); break;
        case RFPLL_HART: rc_hart_lost=true; break;
        case RFPLL_CMD_LATE: now_us+=10000; break;
        }
    }
    return ana[1] | S31_ANA_BUSY;
}
if (filter_busy && addr==ana+1) {
    filter_busy=false;
    if (filter_commands==1) {
        switch (filter_case) {
        case FILTER_CMD_LATE: now_us+=10000; break;
        case FILTER_PHASE_LATE: now_us+=4000000; break;
        case FILTER_GRANT: grant_lost=true; break;
        case FILTER_ROUTE: ana[S31_ANA_CONF2/4]^=BIT(4); break;
        case FILTER_SELECTOR: ana[S31_ANA_CONF1/4]^=BIT(3); break;
        case FILTER_SIBLING: ana[0]^=1; break;
        case FILTER_HART: rc_hart_lost=true; break;
        case FILTER_TSENS: measure_ctrl^=BIT(22); break;
        }
    }
    return ana[1] | S31_ANA_BUSY;
}
if (rc_case && rc_busy && addr==ana+1) {
    if (rc_case==RC_BUSY)
        return ana[1] | S31_ANA_BUSY;
    rc_busy=false;
    if (rc_commands==1) {
        if (rc_case==RC_SELECTOR_DRIFT)
            ana[S31_ANA_CONF1/4]^=BIT(3);
        if (rc_case==RC_ROUTE_DRIFT)
            ana[S31_ANA_CONF2/4]^=BIT(5);
        if (rc_case==RC_SIBLING_DRIFT)
            ana[0]^=1;
        if (rc_case==RC_HART_LOSS)
            rc_hart_lost=true;
        if (rc_case==RC_TSENS_DRIFT)
            measure_clk^=1;
        if (rc_case==RC_GRANT_LOSS)
            grant_lost=true;
        if (rc_case==RC_CMD_LATE)
            now_us+=10000;
    }
    return ana[1] | S31_ANA_BUSY;
}
if (addr==ana && tsens_busy)
    return ana[0] | S31_ANA_BUSY;
if (addr==&model_tsens_clk)
    return model_tsens_clk^(analog_case==ANALOG_CLK_DRIFT && analog_reads==1);
if (addr==fe+0x80c/4)
    return *(u32 *)addr^(analog_case==ANALOG_FE_DRIFT && analog_reads==1);
if (partial_case && master_stores==2 &&
    (addr==fe+0x808/4 || inventory_next)) {
    unsigned offset=inventory_offsets[inventory_next++];
    u32 value=*(u32 *)addr;

    if (!partial_passes && partial_case==PARTIAL_BASE+inventory_next-1)
        value^=1;
    assert(addr==fe+offset/4);
    if (inventory_next==ARRAY_SIZE(inventory_offsets)) {
        inventory_next=0;
        ++partial_passes;
        if (partial_case==PARTIAL_SECOND+partial_stores && partial_passes%2==0)
            value^=1;
        if (partial_case==PARTIAL_GRANT+partial_stores)
            grant_lost=true;
        if (partial_case==PARTIAL_LOCAL+partial_stores)
            now_us+=400000;
        if (partial_case==PARTIAL_LEASE+partial_stores)
            now=r.deadline_ms-300;
        if (partial_case==PARTIAL_PBUS+partial_stores)
            fe[0x89c/4]^=1;
        if (partial_case==PARTIAL_FREQ+partial_stores)
            fe[0x1c/4]^=BIT(31);
        if (partial_case==PARTIAL_TXRX+partial_stores)
            sys[0x18/4]=1;
    }
    return value;
}
if (addr==fe+0x808/4 && master_stores==2) {
    assert(p.worker_pwdet_fe_inventory && !inventory_next);
    ++inventory_passes;
    inventory_next=1;
}
if (inventory_next) {
    unsigned offset=inventory_offsets[inventory_next-1];

    assert(addr==fe+offset/4);
    if (inventory_next++==ARRAY_SIZE(inventory_offsets)) {
        inventory_next=0;
        if ((inventory_passes==1 && inventory_case>=INVENTORY_MID_GRANT &&
             inventory_case<=INVENTORY_MID_DEADLINE) ||
            (inventory_passes==2 && inventory_case>=INVENTORY_EXIT_GRANT))
            inventory_fault(inventory_case);
    }
    return fe[offset/4]^(offset==0x818 && inventory_passes==2 && inventory_case==INVENTORY_DRIFT);
}
if (p.worker_master_trial && master_stores && addr==ana+0x18/4) {
    ++master_reads;
    if ((master_stores==1 && master_case==MASTER_FIRST_READ && master_reads==1) ||
        (master_stores==1 && master_case==MASTER_FIRST_SECOND_READ && master_reads==2) ||
        (master_stores==2 && master_case==MASTER_SECOND_READ && master_reads==1) ||
        (master_stores==2 && master_case==MASTER_SECOND_SECOND_READ && master_reads==2))
        return ana[0x18/4]^1;
}
if (p.worker_pbus_inverse && observation_reads==6 && addr==fe+0x884/4)
    return fe[0x884/4];
if (p.worker_pbus_inverse && pbus_busy_reads && addr==fe+0x890/4) {
    if (p.worker_pbus_group) {
        unsigned command=(pbus_stores-3)/2;
        assert(pbus_stores>=3 && pbus_stores<=17 && pbus_stores%2);
        if (group_case==GROUP_BUSY+command || --pbus_busy_reads)
            return fe[0x890/4] | BIT(31);
        fe[0x898/4]=group_targets[command][0];
        fe[0x89c/4]=group_targets[command][1];
        if (group_case==GROUP_SIBLING+command)
            fe[0x898/4+group_target_word[command]]^=BIT(31);
        return fe[0x890/4];
    }
    bool set=pbus_stores==3;
    assert(pbus_stores==3 || pbus_stores==5);
    if (pbus_case==(set?PBUS_BUSY_SET:PBUS_BUSY_INVERSE))
        return fe[0x890/4] | BIT(31);
    if (pbus_case==PBUS_POLL_GRANT)
        grant_lost=true;
    if (pbus_case==PBUS_POLL_DEADLINE)
        now_us+=200000;
    if (--pbus_busy_reads)
        return fe[0x890/4] | BIT(31);
    fe[0x898/4]=set?0x100:0;
    if (pbus_case==(set?PBUS_WRONG_SET:PBUS_WRONG_INVERSE))
        fe[0x898/4]^=1;
}
for(unsigned i=0;i<ARRAY_SIZE(pbus_offsets);i++) {
    if(addr!=fe+pbus_offsets[i]/4) continue;
    assert(p.worker_pbus_read && p.worker_rf_observe && rf_stores==1 &&
           rf_reads==2 && ana_commands==14 && pmu[0x184/4]==0xffff0000);
    if (p.worker_pbus_inverse)
        return ((u32 *)addr)[0];
    assert(i==pbus_reads%ARRAY_SIZE(pbus_offsets));
    ++pbus_reads;
    if(observation_case==OBS_PBUS_UNSTABLE && pbus_reads==24) return pbus_words[i]^1;
    if(observation_case==OBS_PBUS_UNAVAILABLE && i==11) return U32_MAX;
    if(observation_case==OBS_PBUS_GRANT && pbus_reads==24) grant_lost=true;
    if(observation_case==OBS_PBUS_PHASE && pbus_reads==24) now_us+=31000;
    return pbus_words[i];
}
if (addr==fe+0x448/4 && p.worker_adc_digital && powered_step==6) {
    unsigned read=++adc_reads;
    if (p.worker_master_trial && read==6) {
        if (master_case==MASTER_BASE)
            ana[0x18/4]^=1;
        if (master_case==MASTER_FREQ)
            fe[0x1c/4]^=BIT(31);
        if (master_case==MASTER_TXRX)
            fe[0x890/4]^=BIT(9);
    }
    if (rf_stores==2) {
        assert(final_step==FINAL_OPS && p.worker_adc_digital_pending);
        return fe[0x448/4]^(adc_case==ADC_FINAL_READ && read==12);
    }
    assert(rf_stores==1 && adc_stores<=4);
    if (read%2==0 && adc_stores<4) {
        if (adc_case==ADC_PRE_GRANT+adc_stores)
            grant_lost=true;
        if (adc_case==ADC_PRE_LOCAL+adc_stores)
            now_us+=101000; /* exceed the fixed 100 ms phase */
        if (adc_case==ADC_PRE_DRIFT+adc_stores)
            fe[0x854/4]^=1;
    }
    return fe[0x448/4]^((!adc_stores && adc_case==ADC_BASELINE) ||
                       (adc_stores && read%2==0 && adc_case==ADC_BAD_SECOND+adc_stores-1));
}
if (addr==fe+0x884/4 || addr==fe+0x448/4 ||
    (addr==fe+0x890/4 && (observation_reads==1 || observation_reads==4))) {
    assert(p.worker_rf_observe && rf_stores==1 && rf_reads==2 && ana_commands==14);
    assert(slave[0]==0xaf && slave[1]==0x7f);
    if (!observation_reads)
        assert(pmu[0x184/4]==0xffff0000);
    ++observation_reads;
    if (addr==fe+0x884/4) {
        if (observation_case==OBS_UNSTABLE && observation_reads==4)
            return BIT(2);
        if (observation_case==OBS_UNAVAILABLE)
            return U32_MAX;
        if (observation_case==OBS_TRIGGER)
            return BIT(1);
        if (observation_case==OBS_PHASE)
            now_us+=31000;
        if (observation_case==OBS_WINDOW)
            now_us+=131000;
        if (observation_case==OBS_SESSION)
            now=r.deadline_ms;
        if (observation_case==OBS_GRANT)
            grant_lost=true;
        if (observation_case==OBS_POWER)
            pmu[0x184/4]=0;
        if (observation_case==OBS_CLOCK && observation_reads==1)
            pmu[0x1d4/4]^=1;
    }
    if (addr==fe+0x890/4 && observation_case==OBS_BUSY)
        return BIT(31);
    return *(u32 *)addr;
}
if (addr==final_poll_addr) {
    if (final_case==FINAL_LATE_COMPLETION)
        now_us+=10000;
    if (now_us<final_ready_us)
        return *(u32 *)addr | S31_ANA_BUSY;
    final_poll_addr=NULL;
}
if(model_ana) {
    for(unsigned i=0;i<ARRAY_SIZE(ana);i++)
        if(addr==ana+i) return ana[i];
}
if(p.worker_rf_pwr &&
   (addr==pmu+0x184/4 || addr==pmu+0x1c8/4 || addr==pmu+0x1cc/4 ||
    addr==pmu+0x1d0/4 || addr==pmu+0x1d4/4))
    return *(u32 *)addr;
assert(addr==sys+0x18/4||addr==sys+0x14/4||(mac_case && addr==sys+0x10/4)||addr==fe+0x890/4||addr==lp+0x28/4||addr==fe+0x800/4||addr==fe+0x400/4||addr==pmu+0x1c/4||addr==pmu+0x208/4||addr==ana+0x18/4||addr==&bb80);++reads;return *(u32 *)addr ^ (reads==bad_read);}
static void writel(u32 value,void *addr)
{
    if (d75_case && window_active()) {
        for (unsigned i=0;i<ARRAY_SIZE(iso_regs);i++)
            assert(addr!=iso_regs+i);
        if (addr==lp+3 || addr==lp+6) {
            static const unsigned offsets[]={3,6,6,6,6,3};
            static const u32 values[]={1,5,7,5,4,0};

            assert(!sys[0x18/4] && mac_regs[0]==MAC_DISABLED_CTRL &&
                   d75_lp_stores<ARRAY_SIZE(values));
            assert(addr==lp+offsets[d75_lp_stores] && value==values[d75_lp_stores]);
            ++d75_lp_stores;
            *(u32 *)addr=value;
            return;
        }
        if (addr==sys+0x18/4) {
            unsigned edge=++d75_bb_stores;

            assert(d75_lp_stores==3 && lp[3]==1 && lp[6]==7 && edge<=2 &&
                   value==(edge==1 ? 2u : 0u) && mac_regs[0]==MAC_DISABLED_CTRL);
            if ((edge==1 && d75_case==D75_DROP_SET) ||
                (edge==2 && d75_case==D75_DROP_RESTORE))
                return;
            *(u32 *)addr=value;
            if (edge==1 && d75_case==D75_OWNER)
                b.runtime_owner=NULL;
            if (edge==1 && d75_case==D75_TX)
                iso_regs[0]^=1;
            return;
        }
    }
    if (window_active() && addr==reload_regs+1) {
        unsigned edge=++d92_stores;

        assert(p.worker_mac_rx_format_d92 && edge<=2);
        assert(mac_regs[0]==MAC_DISABLED_CTRL && fe[0x890/4]==0x4080ca50);
        assert(!dma_frees && !grant_lost);
        assert(window_stores==(edge==1 ? 0u : d75_case==D75_DROP_ENABLE ? 1u : 2u));
        assert(reload_regs[1]==(edge==1 ? 0x00280100 : 0x00280101));
        assert(value==(edge==1 ? 0x00280101 : 0x00280100));
        reload_regs[1]=value;
        return;
    }
    if (window_active() && addr==survey_regs+2) {
        unsigned edge=++sniffer_stores;

        assert(sniffer_case && edge<=6 && sniffer_logs==edge && sniffer_verified==edge-1);
        assert(window_stores==(edge<=3 ? 0u : 2u) && release_verified==(edge<=3 ? 0u : 2u));
        assert(survey_regs[2]==sniffer_words[edge-1] && value==sniffer_words[edge]);
        assert(mac_regs[0]==MAC_DISABLED_CTRL && mac_regs[1]==MAC_D51_BASE);
        assert(fe[0x890/4]==0x4080ca50 && sys[0x14/4]==0x001be7ff && !dma_frees);
        sniffer_reads=0;
        if (sniffer_case!=SNIFF_DROP+edge-1)
            survey_regs[2]=value;
        if (sniffer_case==SNIFF_POST_TX+edge-1)
            iso_regs[0]^=1;
        return;
    }
    if (window_active() && release_case() && addr==fe+0x890/4 &&
        window_analog==20 && release_stores<2) {
        unsigned edge=++release_stores;
        u32 old=edge==1 ? 0x4080ca50 : 0x4080c850;

        assert(release_logs==edge && release_verified==edge-1);
        assert((window_stores==2*(edge-1) || (d75_case && edge==2 && window_stores<2)) && mac_regs[0]==MAC_DISABLED_CTRL);
        assert(fe[0x890/4]==old && p.rx_pbus.status==old && value==(old^BIT(9)));
        assert(!(value&0x30000) && (value&0xc00)==0x800);
        assert(fe[0x8a0/4]==0x01017e00 && fe[0x8a4/4]==0x00040000);
        assert(sys[0x14/4]==0x001be7ff && !grant_lost && !dma_frees);
        if (window_case==(edge==1 ? REL_DROP : REL_RESTORE_DROP))
            return;
        fe[0x890/4]=value;
        if (window_case==(edge==1 ? REL_POST_GRANT : REL_RESTORE_POST_GRANT))
            grant_lost=true;
        if (window_case==(edge==1 ? REL_POST_TIME : REL_RESTORE_POST_TIME))
            now_us+=4000001;
        return;
    }
    if (window_active() && addr==mac_regs) {
        unsigned attempt=++window_stores;

        assert(attempt<=2 && window_wmbs==1 && window_analog==20);
        assert((d75_case || window_hold==(attempt==2)) && !grant_lost && !dma_frees);
        assert(value==(attempt==1 ? model_window_active_ctrl() : MAC_DISABLED_CTRL));
        assert(reload_regs[1]==(p.worker_mac_rx_format_d92 ? 0x00280101 : 0x00280100));
        if (d75_case) {
            assert(sys[0x18/4]==2 && d75_bb_stores==1 && d75_lp_stores==3);
            assert(mac_regs[0]==(attempt==1 ? MAC_DISABLED_CTRL : model_window_active_ctrl()));
            if ((attempt==1 && d75_case==D75_DROP_ENABLE) ||
                (attempt==2 && d75_case==D75_DROP_DISABLE))
                return;
        }
        assert(fe[0x890/4]==(release_case() ? 0x4080c850 : 0x4080ca50) &&
               fe[0x8a0/4]==0x01017e00 &&
               fe[0x8a4/4]==0x00040000 && sys[0x14/4]==0x001be7ff);
        if (release_case())
            assert(release_stores==1 && release_verified==1);
        if (sniffer_case)
            assert(sniffer_stores==3 && sniffer_verified==3 && survey_regs[2]==0x3e440);
        if ((attempt==2 && (window_case==WIN_DISABLE_FAULT || window_case==REL_DISABLE_DROP)) ||
            (attempt==1 && window_case==REL_ENABLE_DROP))
            return;
        if (p.worker_mac_rx_beacon_reload_d93 && attempt==1) {
            if (d93_case==D93_LEGACY_ENABLE)
                value=MAC_ORIGINAL_CTRL;
            if (d93_case==D93_BEACON_ONLY)
                value=0x0805b000;
        }
        mac_regs[0]=value;
        if (window_case==WIN_POST_GRANT || (attempt==2 && window_case==REL_DISABLE_GRANT))
            grant_lost=true;
        if (window_case==WIN_POST_TIME || (attempt==2 && window_case==REL_DISABLE_TIME))
            now_us+=4000001;
        return;
    }
    if (enable_started && !window_active()) {
        unsigned attempt=++enable_stores;

        assert(attempt<=2 && attempt==enable_store_logs && addr==mac_regs);
        assert(value==(MAC_DISABLED_CTRL|(attempt==1 ? BIT(31) : 0)));
        assert(enable_words==attempt*4 && enable_rmbs==attempt*2 && enable_wmbs==1);
        if (iso_case)
            assert(iso_words==attempt*ARRAY_SIZE(iso_addrs));
        assert(!grant_lost && !dma_frees && clock_stores==2 && mac_claims==3);
        assert(reload_claims==2 && state_claims==6 && fe[0x890/4]==0x00800a50);
        assert(sys[0x14/4]==0x001be7ff && mac_regs[1]==MAC_D51_BASE);
        if ((attempt==1 && enable_case==ENABLE_DROP) ||
            (attempt==2 && enable_case==ENABLE_DROP_INVERSE))
            return;
        mac_regs[0]=value;
        if (enable_case==ENABLE_RESERVED)
            mac_regs[0]^=BIT(27);
        if (enable_case==ENABLE_GRANT)
            grant_lost=true;
        if (enable_case==ENABLE_DEADLINE)
            now_us+=2000001;
        if (enable_case==ENABLE_LEASE_SPLIT && attempt==1)
            now_us+=1000000;
        return;
    }
    if (reload_prep() && joint_summary && addr==reload_regs) {
        assert(reload_stores==2 && prep_logs==1 && !prep_attempts++ &&
               value==0x10000000 && reload_rmbs==12 && !reload_wmbs);
        assert(reload_claims==2 && reload_maps==2 && clock_stores==2 && !dma_frees);
        assert(state_logs==24 && !p.worker_rx_clock_on && !p.rx_pbus.active);
        assert(fe[0x890/4]==0x00800a50 && mac_regs[0]==MAC_DISABLED_CTRL &&
               sys[0x14/4]==0x001be7ff && mac_regs[6]==0x2f000000);
        reload_regs[0]=reload_case==RELOAD_PREP_DROP ? 0x1000000c :
            reload_case==RELOAD_PREP_DRIFT ? value^BIT(16) : value;
        if (reload_case==RELOAD_PREP_GRANT)
            grant_lost=true;
        if (reload_case==RELOAD_PREP_DEADLINE)
            now_us+=2000001;
        return;
    }
    if (reload_case && joint_summary && !window_active()) {
        static const unsigned indices[]={4,5,1,0};
        const u32 values[]={0x000fffff,4,mac_dma_handle(),MAC_DISABLED_CTRL|BIT(0)};
        unsigned n=reload_stores++;

        assert(n<4 && reload_store_logs==n+1 && addr==mac_regs+indices[n] && value==values[n]);
        assert(reload_claims==2 && reload_maps==2 && clock_stores==2 && !dma_frees);
        assert(state_logs==24 && !p.worker_rx_clock_on && !p.rx_pbus.active);
        assert(fe[0x890/4]==0x00800a50 && mac_regs[0]==MAC_DISABLED_CTRL &&
               sys[0x14/4]==0x001be7ff && mac_regs[6]==0x2f000000);
        assert(reload_wmbs==(n>=2 ? n-1 : 0) && reload_rmbs==4*(n+1)+(reload_prep() && n>=2 ? 4 : 0));
        if (reload_case==RELOAD_WINDOW_BAD+n && n<3)
            return;
        mac_regs[indices[n]]=n==2 ? MAC_D51_BASE : value;
        if (reload_case==RELOAD_GRANT)
            grant_lost=true;
        if (reload_case==RELOAD_DEADLINE)
            now_us+=2000001;
        if (reload_case==RELOAD_FE_DRIFT)
            fe[0x890/4]^=BIT(10);
        if (n==3) {
            mac_regs[2]=0x12345;
            mac_regs[3]=0x34567;
            mac_regs[7]=0x80000000;
            if (reload_case==RELOAD_CTRL_DRIFT)
                mac_regs[0]^=BIT(27);
            if (reload_case==RELOAD_QUEUE_DRIFT)
                clock_mac_regs[0]^=1;
        }
        return;
    }
    if (clock_active && addr==mac_regs+1) {
        unsigned attempt=++base_stores;

        assert(base_case && attempt<=2 && p.mac_on_base_attempted==attempt &&
               p.mac_on_base_verified==attempt-1);
        assert(!grant_lost && now<r.deadline_ms && !dma_frees && mac_maps==3 &&
               clock_maps==clock_claim_count() && clock_stores==2 &&
               sys[S31_MODEM_CLK_CONF1/4]==0x001be7ff && base_wmbs==1);
        assert(base_rmbs==(attempt==1 ? 1 : 3));
        assert(value==(attempt==1 ? mac_dma_handle() : MAC_ORIGINAL_BASE));
        if (attempt==1 && base_case==BASE_LOW)
            value=MAC_D51_BASE;
        if ((attempt==1 && base_case==BASE_FORWARD_BAD) ||
            (attempt==2 && base_case==BASE_INVERSE_BAD))
            value^=4;
        *(u32 *)addr=value;
        if (attempt==2 && window_case) {
            rx_agc[0x30/4]=window_case==WIN_GATE_ALREADY_ENABLED ? 0xc3c4bef5 : 0xe3c4bef5;
            rx_agc[0x2c/4]=0x32404ffe;
        }
        if (base_case==(attempt==1 ? BASE_GRANT_FORWARD : BASE_GRANT_INVERSE))
            grant_lost=true;
        if (base_case==(attempt==1 ? BASE_TIME_FORWARD : BASE_TIME_INVERSE))
            now_us+=(u64)S31_MAC_CLOCK_MS*1000+1;
        return;
    }
    if (clock_active && addr==sys+S31_MODEM_CLK_CONF1/4) {
        unsigned stage=++clock_stores;

        assert(!grant_lost && stage<ARRAY_SIZE(clock_sequence));
        assert(!state_stopped && (!state_case || (state_claims==6 && state_maps==6)));
        assert(!reload_case || (stage<=2 && reload_claims==2 && reload_maps==2));
        assert(p.mac_clock_attempted==stage && p.mac_clock_verified==stage-1);
        assert(sys[S31_MODEM_CLK_CONF1/4]==clock_sequence[stage-1] &&
               value==clock_sequence[stage]);
        for (unsigned i=0;i<18;i++)
            assert(clock_observed[stage-1][i]==(base_case && stage==3 ? 10 : 2));
        if (clock_case!=CLOCK_DROP+stage-1)
            *(u32 *)addr=value;
        if (clock_case==CLOCK_GRANT+stage-1)
            grant_lost=true;
        if (clock_case==CLOCK_LEASE+stage-1)
            now=r.deadline_ms;
        if (clock_case==CLOCK_LOCAL+stage-1)
            now_us+=(u64)S31_MAC_CLOCK_MS*1000+1;
        return;
    }
    assert(!clock_active || joint_active());
    assert(!policy_started || joint_active());
    for (unsigned i=0;i<ARRAY_SIZE(mac_regs);i++) {
        if (addr!=&mac_regs[i])
            continue;
        static const struct { unsigned index, reads; u32 value; } order[] = {
            { 0, 18, MAC_DISABLED_CTRL },
            { 4, 22, 0x000fffff },
            { 5, 26, 4 },
            { 1, 36, 0 }, /* Value comes from the allocation. */
            { 1, 42, MAC_ORIGINAL_BASE },
            { 5, 52, 0 },
            { 4, 56, 0x0007ffff },
        };

        assert(!grant_lost && dma_allocs==1 && !dma_frees);
        assert(mac_maps==3 && !p.rx_pbus.active && !p.worker_rx_clock_on);
        assert(sys[0x14/4]==0x003be5ff && !sys[0x10/4] && !sys[0x18/4]);
        assert(fe[0x890/4]==0x00800a50);
        assert(mac_stores<ARRAY_SIZE(order));
        assert(i==order[mac_stores].index);
        assert(value==(mac_stores==3 ? mac_dma_handle() : order[mac_stores].value));
        assert(mac_reads==order[mac_stores].reads);
        assert(mac_regs[0]==(mac_stores ? MAC_DISABLED_CTRL : MAC_ORIGINAL_CTRL));
        if (i==1)
            assert(mac_regs[4]==0x000fffff && mac_regs[5]==4 && mac_regs[6]==0x2f000000);
        ++mac_stores;
        if ((mac_case==MAC_DISABLE_DROP && i==0) ||
            (mac_case==MAC_DROP && mac_stores==4) ||
            ((mac_case==MAC_RESTORE || mac_case==MAC_D51_RESTORE) && mac_stores==5) ||
            (mac_case==MAC_WINDOW_RESTORE && mac_stores==7))
            return;
        mac_regs[i]=value;
        if (mac_stores==4 && mac_case>=MAC_D51_OK && mac_case<=MAC_D51_GUARD)
            mac_regs[i]=MAC_D51_BASE | (mac_case==MAC_D51_EXTRA_BITS ? BIT(23) : 0);
        if (mac_stores==4 && mac_case==MAC_D51_OTHER_DMA)
            mac_regs[i]=MAC_D51_BASE + MAC_OTHER_DMA_DELTA;
        if (mac_case==MAC_GRANT && mac_stores==4)
            grant_lost=true;
        return;
    }
    if (analog_rx_case && rx_logs) {
        static const struct { u32 latch; unsigned offset, shift, value; } commands[] = {
            { 0x5ffa8011, 0x8a0,  0,   0 },
            { 0x5ffb0051, 0x8a4, 18,   1 },
            { 0x5ffa8015, 0x8a4,  9,   0 },
            { 0x5ffa9001, 0x8a0, 18,  64 },
            { 0x5ffb2fc1, 0x8a0,  9, 191 },
            { 0x5ffae245, 0x894,  9, 393 },
            { 0x5ffb0005, 0x894,  0,   0 },
            { 0x5ffa8001, 0x8a0, 18,   0 },
            { 0x5ffa8005, 0x894,  9,   0 },
            { 0x5ffb0005, 0x894,  0,   0 },
            { 0x5ffb0001, 0x8a0,  9,   0 },
            { 0x5ffb0011, 0x8a4, 18,   0 },
        };
        const struct { u32 *addr, value; } steps[] = {
            { fe+0x88c/4, 0x3bf87fff }, { fe+0x884/4, 0x5ffa0001 },
            { fe+0x890/4, 0x4080ca50 },
            [17] = { rx_agc+0x18/4, 0x92a22345 }, { rx_agc+0x18/4, 0x92a22345 },
            { rx_noise, 0x1357 }, { rx_noise+1, 0x2469 },
            { rx_agc+0x30/4, 0x92222345 },
            { rx_agc+0x2c/4, 0x32d6cf01 }, { rx_agc+0x2c/4, 0x3256cf01 },
            { rx_agc+0x30/4, 0xb2222345 },
            { rx_noise+1, 0x2468 }, { rx_noise, 0x1356 },
            { rx_agc+0x18/4, 0x92a22345 }, { rx_agc+0x18/4, 0x92222345 },
            [39] = { fe+0x890/4, 0x40800a50 },
            { fe+0x884/4, 0x5ffb0010 }, { fe+0x88c/4, 0x3ff87fff },
            { fe+0x884/4, 0x5ffa0000 },
        };
        unsigned n=window_active() ? window_analog++ :
            joint_active() ? joint_stores++ : analog_rx_stores++;

        if (window_active() && n>=20) {
            assert(mac_regs[0]==MAC_DISABLED_CTRL);
            assert(d75_case ? (!sys[0x18/4] && d75_lp_stores==6) : window_stores==2);
            if (release_case())
                assert(release_stores==2 && release_verified==2);
            if (sniffer_case)
                assert(sniffer_verified==6 && survey_regs[2]==0x1e7c0);
        }

        assert(!state_stopped);

        if (!p.worker_rx_noise) {
            assert(addr!=rx_agc+0x18/4 && addr!=rx_noise && addr!=rx_noise+1);
            if (n>=17)
                n+=4;
            if (n>=25)
                n+=4;
        }
        assert(!grant_lost && now<r.deadline_ms && !sys[0x18/4]);
        assert(!(fe[0x890/4] & 0x30000) && (fe[0x890/4] & 0xf00)==0xa00);
        assert(fe[0x1c/4]==(BIT(31)|BIT(18)) && !fe[0x28/4]);
        assert(!(fe[0x8a0/4]&0x1ff) && !(fe[0x8a4/4]&0x3fe00));
        assert(fe[0x894/4]&BIT(20));
        if ((n>=3 && n<17) || (n>=29 && n<39)) {
            unsigned index=n<17 ? n-3 : n-29+14;
            unsigned i=index/2;
            u32 mask=0x1ffu << commands[i].shift;
            u32 *word=fe+commands[i].offset/4;

            assert(addr==fe+0x884/4 && value==(commands[i].latch | (index%2 ? 0 : BIT(1))));
            assert(!analog_rx_busy && fe[0x890/4]==0x4080ca50);
            if (!(index%2)) {
                if (analog_rx_case==RX_ANALOG_INVERSE && n==29)
                    return;
                *word=(*word & ~mask) | (commands[i].value << commands[i].shift);
                analog_rx_busy=2;
                if (analog_rx_case==RX_ANALOG_SIBLING && n==11)
                    fe[0x898/4]^=BIT(31);
            }
        } else {
            u32 expected=steps[n].value;

            if (window_case && joint_active()) {
                if (addr==rx_agc+0x30/4)
                    expected=n==21 || window_case==WIN_GATE_ALREADY_ENABLED ? 0xc3c4bef5 : 0xe3c4bef5;
                if (addr==rx_agc+0x2c/4)
                    expected=0x32404ffe | (n==22 ? BIT(23) : 0);
            }
            assert(n<ARRAY_SIZE(steps) && addr==steps[n].addr && value==expected);
            if (analog_rx_case==RX_ANALOG_NOISE_READBACK && n==19)
                return;
            if (n==1)
                fe[0x890/4]|=BIT(30);
            if (n==41)
                fe[0x890/4]&=~BIT(30);
        }
        *(u32 *)addr=value;
        if (joint_active()) {
            assert(clock_stores==2 && sys[0x14/4]==0x001be7ff);
            assert(mac_regs[0]==MAC_DISABLED_CTRL &&
                   mac_regs[1]==(window_active() ? MAC_D51_BASE : MAC_ORIGINAL_BASE));
            if (joint_case==JOINT_DROP+joint_stores-1)
                grant_lost=true;
        }
        return;
    }
    if (active_case && rx_logs) {
        const struct { u32 *addr, value; } steps[] = {
            { &fe[0x890/4], 0x0080ca50 },
            { &rx_agc[0x30/4], 0x92222345 },
            { &rx_agc[0x2c/4], 0x32d6cf01 },
            { &rx_agc[0x2c/4], 0x3256cf01 },
            { &rx_agc[0x30/4], active_case==ACTIVE_ALREADY_ENABLED ? 0x92222345 : 0xb2222345 },
            { &fe[0x890/4], 0x00800a50 },
        };
        unsigned n=active_stores++;

        assert(n<ARRAY_SIZE(steps) && addr==steps[n].addr && value==steps[n].value);
        assert(!grant_lost && now<r.deadline_ms && !sys[0x18/4]);
        assert(!(fe[0x890/4] & 0x30000) && (fe[0x890/4] & 0xf00)==0xa00);
        assert(fe[0x1c/4]==(BIT(31)|BIT(18)) && !fe[0x28/4]);
        *(u32 *)addr=value;
        if (active_case==ACTIVE_TX_DRIFT && n==2)
            fe[0x890/4]|=BIT(16);
        return;
    }
    if (p.worker_rx_bootstrap && sar2_logs) {
        static const u32 gain[] = { 0x40200000, 0xe2010080, 0xfe };
        unsigned n=rx_stores++;

        assert(!grant_lost && ana[S31_ANA_CONF1/4]==0xf7ff &&
               ana[S31_ANA_CONF2/4]==0x2004 && !sys[0x18/4]);
        assert(fe[0x1c/4]==(BIT(31)|BIT(18)) && !fe[0x28/4]);
        if (n<316) {
            unsigned port=n%4;

            if (port<3) {
                assert(addr==&fe[0x848/4+port] && value==gain[port]);
                *(u32 *)addr=value;
            } else {
                assert(addr==&fe[0x844/4] && value==(0xabc80000 | ((n/4)<<11)));
                /* Strobe clears. The port gives no gain RAM readback. */
                fe[0x844/4]=value & ~BIT(19);
            }
            if (n==3 && rx_case==RX_GRANT)
                grant_lost=true;
            if (n==3 && rx_case==RX_DEADLINE)
                now_us+=4000001;
            if (n==315 && rx_case==RX_FE_GUARD)
                fe[0x890/4]^=BIT(0);
        } else {
            unsigned step=n-316;

            assert(step<ARRAY_SIZE(rx_registers));
            assert(addr==rx_registers[step].addr && value==rx_registers[step].value);
            *(u32 *)addr=value;
        }
        return;
    }
    if (p.worker_post_cap) {
        for (unsigned i=0;i<ARRAY_SIZE(post_ram);i++) {
            if (addr!=&post_ram[i])
                continue;
            assert(cap_logs==1 && !grant_lost && !post_reads && !post_fe_writes);
            assert(ana[0x1c/4]==0xf7ff && fe[0x1c/4]==(BIT(31)|BIT(18)) &&
                   !fe[0x28/4]);
            assert(i==post_writes++);
            post_ram[i]=value;
            if (post_case==POST_GUARD && post_writes==12)
                grant_lost=true;
            return;
        }
        if (addr==&post_fe[0] || addr==&post_fe[1]) {
            static const u32 steps[]={0xa2001200,0xa6001200,0x88ff3421,0x88ffff21};
            unsigned step=post_fe_writes++;

            assert(!grant_lost && post_reads==45 && step<ARRAY_SIZE(steps));
            assert(addr==&post_fe[step<2] && value==steps[step]);
            if (post_case!=POST_BAD_FE || step!=2)
                *(u32 *)addr=value;
            return;
        }
    }

    if (addr==&model_tsens_clk || addr==&measure_ctrl || addr==&measure_clk ||
        addr==&measure_int || addr==&measure_wake || addr==&measure_rate) {
        static u32 *const regs[]={
            &model_tsens_clk,&model_tsens_clk,&model_tsens_clk,
            &measure_clk,&measure_int,&measure_ctrl
        };
        static const u32 steps[]={
            BIT(30),BIT(30)|BIT(31),BIT(30),0x00800201,BIT(4),0x00c18400
        };
        unsigned step=measure_stores++;
        unsigned expected=step;

        if (measure_case==MEASURE_MASK_CLEAR && step>=4)
            expected++;
        assert(measure_case && expected<ARRAY_SIZE(steps));
        assert(addr==regs[expected] && value==steps[expected]);
        assert(!grant_lost && !sys[0x18/4]);
        assert(master_stores==2 && partial_stores==13 && tsens_commands==1);
        assert(ana[0]==0x002f0669 && ana[0x1c/4]==0xf7ff && ana[0x20/4]==0x2004);
        assert(fe[0x448/4]==0x16100003 && pmu[0x208/4]==0xc0000000);
        if (addr==&measure_ctrl)
            assert(measure_int==BIT(4) && !(measure_wake & BIT(30)) && measure_rate==20);
        ++writes;
        if (measure_case!=MEASURE_DROP+step)
            *(u32 *)addr=value | (addr==&measure_ctrl ? measure_ctrl & 0x1ffu : 0);
        if (measure_case==MEASURE_GRANT+step)
            grant_lost=true;
        if (measure_case==MEASURE_LATCH && step==2)
            ana[0]^=BIT(16);
        if (measure_case==MEASURE_LEASE && step==3)
            now=r.deadline_ms;
        return;
    }
    if (p.worker_master_trial && addr==ana+0x18/4) {
        ++master_stores;
        assert(master_stores<=2 && p.worker_master_stores==master_stores);
        assert(value==(master_stores==1 ? 0x2900e408 : 0x2900e448));
        assert(rf_stores==1 && adc_stores==2 && slave_writes==2);
        if (master_stores==2)
            assert(master_reads>=2);
        if (master_stores==2 && inventory_case>=INVENTORY_ENTRY_GRANT &&
            inventory_case<=INVENTORY_ENTRY_TXRX)
            inventory_fault(inventory_case);
        if (master_stores==2 && partial_case==PARTIAL_SHORT)
            now=r.deadline_ms-399;
        master_reads=0;
        ++writes;
        if (master_case!=MASTER_DROP_SECOND || master_stores==1)
            ana[0x18/4]=value;
        if (master_case==MASTER_GRANT_FIRST+master_stores-1)
            grant_lost=true;
        if (master_case==MASTER_TIME_FIRST+master_stores-1)
            now_us+=101000;
        if (master_case==MASTER_ADC_FIRST && master_stores==1)
            fe[0x448/4]^=1;
        if (master_case==MASTER_ROUTE_SECOND && master_stores==2)
            ana[0x20/4]^=1;
        return;
    }
    if (p.worker_sar2_xtal && post_logs) {
        static const u32 selectors[] = { 0xffff, 0xfeff, 0xffff, 0xf7ff };
        static const u32 sar2_program[] = { 0x0469, 0x01a50469, 0x0469,
                                           0x01780369, 0x0369 };
        static const u32 xtal_reads[] = { 0x0961, 0x0761, 0x0a61 };
        static const u8 xtal_bytes[] = { 0xd3, 0x20, 0x17 };
        unsigned sar2_count=sar2_case==SAR2_SKIP ? 1 : ARRAY_SIZE(sar2_program);

        assert(!grant_lost && ana[S31_ANA_CONF2/4]==0x2004);
        assert(fe[0x1c/4]==(BIT(31)|BIT(18)) && !fe[0x28/4]);
        ++writes;
        if (addr==ana+S31_ANA_CONF1/4) {
            assert(sar2_commands>=sar2_count);
            assert(sar2_selects<ARRAY_SIZE(selectors) && value==selectors[sar2_selects++]);
            *(u32 *)addr=value;
            if (sar2_case==SAR2_BAD_ROUTE && value==0xfeff)
                ana[S31_ANA_CONF2/4]^=BIT(10);
            return;
        }
        if (sar2_commands<sar2_count) {
            unsigned step=sar2_commands++;

            assert(addr==ana && ana[S31_ANA_CONF1/4]==0xf7ff);
            assert(value==sar2_program[step]);
            if (value & S31_ANA_WR) {
                if (step==1)
                    sar2_code=(value>>16) & 255;
                else
                    sar2_init=(value>>16) & 255;
                ana[0]=value;
            } else {
                u8 result=step==4 ? sar2_init : sar2_code;

                if ((step==2 && sar2_case==SAR2_BAD_CODE) ||
                    (step==4 && sar2_case==SAR2_BAD_INIT))
                    result^=BIT(4);
                ana[0]=value | ((u32)result<<16);
            }
            if (sar2_case==SAR2_SIBLING && step==1)
                ana[1]^=BIT(16);
            return;
        }

        unsigned step=sar2_commands++-sar2_count;

        assert(addr==ana+1 && ana[S31_ANA_CONF1/4]==0xfeff);
        assert(sar2_selects==2 && step<ARRAY_SIZE(xtal_reads) && value==xtal_reads[step]);
        ana[1]=value | ((u32)xtal_bytes[step]<<16);
        if (sar2_case==SAR2_XTAL_GRANT)
            grant_lost=true;
        return;
    }
    if (p.worker_rfpll_freq && rfpll_logs) {
        static const u32 selectors[]={0xffff,0xffdf,0xffff,0xffef,0xffff,0xffdf,
                                     0xffff,0xffef,0xffff,0xffdf,0xffff,0xf7ff};
        unsigned slave=value&255, reg=(value>>8)&255;
        unsigned program_count=FREQ_PROGRAM_COUNT;

        assert(!freq_refusal_writes);
        ++writes;
        assert(!grant_lost && !sys[0x18/4] && model_tsens_clk==BIT(30));
        assert(ana[0]==0x002f0669 && ana[S31_ANA_CONF2/4]==0x2004);
        if (addr==ana+S31_ANA_CONF1/4) {
            assert(freq_selects<ARRAY_SIZE(selectors));
            if (value==0xf7ff && !freq_success()) {
                assert(ana[S31_ANA_CONF1/4]==0xffff);
            } else {
                assert(value==selectors[freq_selects] ||
                       (value==0xffff && freq_selects%2==0));
            }
            ++freq_selects;
            *(u32 *)addr=value;
            return;
        }

        assert(addr==ana+1 && (slave==0x62 || slave==0x63));
        assert(ana[S31_ANA_CONF1/4]==(slave==0x62 ? 0xffdfu : 0xffefu));
        unsigned index=freq_commands++;
        unsigned poll_count=freq_case==FREQ_TIMEOUT ? 32 :
                            (freq_case==FREQ_SAMPLED_EDGE || freq_case==FREQ_PHASE_LATE) ? 2 : 1;
        unsigned final_start=program_count+2*poll_count-1;
        if (index<program_count) {
            assert(value==(p.worker_rfpll_ch7 ? freq_program_ch7[index] : freq_program[index]) && !freq_waits);
        } else if (index<final_start) {
            unsigned sample=index-program_count;

            assert(value==(sample%2 ? 0x0f62u : 0x0762u));
            assert(freq_waits==(sample+1)/2+1 && freq_rf[0]==0x68);
            if (freq_case==FREQ_STALE_BUS)
                return;
        } else if (index-final_start<ARRAY_SIZE(freq_final)) {
            assert(freq_success() || freq_case==FREQ_FINAL_SDM || cap_sampled());
            assert(value==freq_final[index-final_start]);
        } else {
            static const u32 high[]={0x0162,0x01990162,0x0162,0x0262};
            static const u32 low[]={0x0162,0x01990162,0x0162,0x0262,0x01bf0262,0x0262};
            unsigned step=index-final_start-ARRAY_SIZE(freq_final);

            assert(p.worker_rfpll_cap && cap_sampled());
            if (freq_case==CAP_LOW)
                assert(step<ARRAY_SIZE(low) && value==low[step]);
            else
                assert(step<ARRAY_SIZE(high) && value==high[step]);
            if (freq_case==CAP_GRANT && step==2)
                grant_lost=true;
            if (freq_case==CAP_DEADLINE && step==2)
                now_us+=8000000;
        }

        if (index==FREQ_CLEAR_INDEX-1) {
            if (freq_case==FREQ_ANA_SKIPPED) {
                freq_rf[0]=0x08;
                freq_refusal_writes=writes;
            }
            if (freq_case==FREQ_ANA_BEFORE) {
                ana[0x18/4]=0x2100e448;
                freq_refusal_writes=writes;
            }
        }
        if (index==FREQ_CLEAR_INDEX &&
            (freq_clears() || (freq_case>=FREQ_ANA_OTHER_BIT &&
                              freq_case<=FREQ_ANA_RESOURCE_LOSS))) {
            ana[0x18/4]=0x2100e448;
            switch (freq_case) {
            case FREQ_ANA_CLEAR:
            case FREQ_ANA_WRONG_BYTE:
            case FREQ_ANA_STALE_BYTE:
            case FREQ_ANA_REASSERT:
                break;
            case FREQ_ANA_OTHER_BIT:
                ana[0x18/4]^=BIT(28);
                break;
            case FREQ_ANA_LOW24:
                ana[0x18/4]^=BIT(3);
                break;
            case FREQ_ANA_RESOURCE_LOSS:
                fe[0x400/4]^=BIT(0);
                break;
            }
            if (!freq_clears())
                freq_refusal_writes=writes;
        }
        if (index==FREQ_CLEAR_INDEX+1 &&
            (freq_case==FREQ_ANA_LATE || freq_case==FREQ_ANA_WRONG_BYTE ||
             freq_case==FREQ_ANA_STALE_BYTE)) {
            if (freq_case==FREQ_ANA_LATE)
                ana[0x18/4]=0x2100e448;
            freq_refusal_writes=writes;
            if (freq_case==FREQ_ANA_STALE_BYTE)
                return;
        }
        if (index==FREQ_CLEAR_INDEX+4 && freq_case==FREQ_ANA_REASSERT) {
            assert(value==0x01280062);
            ana[0x18/4]=0x2900e448;
            freq_refusal_writes=writes;
        }

        if (index==FREQ_SET_INDEX-1) {
            if (freq_case==FREQ_SET_SKIPPED || freq_case==FREQ_SET_WRONG_WRITE) {
                freq_rf[0]=freq_case==FREQ_SET_SKIPPED ? 0x68 : 0x29;
                freq_refusal_writes=writes;
            }
            if (freq_case==FREQ_SET_EARLY) {
                ana[0x18/4]=0x2900e448;
                freq_refusal_writes=writes;
            }
        }
        if (index==FREQ_SET_INDEX && (freq_case>=FREQ_PAIRED &&
                                      freq_case<=FREQ_SET_SIBLING)) {
            assert(value==0x01680062 && ana[1]==0x00280062);
            if (freq_case!=FREQ_SET_LATE)
                ana[0x18/4]=0x2900e448;
            switch (freq_case) {
            case FREQ_HIGH_CLEARS: ana[0x18/4]=0x2100e448; break;
            case FREQ_SET_OTHER_BIT: ana[0x18/4]^=BIT(28); break;
            case FREQ_SET_LOW24: ana[0x18/4]^=BIT(3); break;
            case FREQ_SET_RESOURCE_LOSS: fe[0x400/4]^=BIT(0); break;
            case FREQ_SET_LEASE_LOSS: grant_lost=true; break;
            case FREQ_SET_ROUTE: ana[S31_ANA_CONF2/4]^=BIT(7); break;
            case FREQ_SET_SELECTOR: ana[S31_ANA_CONF1/4]^=BIT(4); break;
            case FREQ_SET_SIBLING: ana[0]^=1; break;
            }
            if (freq_case!=FREQ_PAIRED && freq_case!=FREQ_SET_WRONG_BYTE &&
                freq_case!=FREQ_SET_STALE_BYTE && freq_case!=FREQ_SET_CHATTER &&
                freq_case!=FREQ_SET_LATE && freq_case!=FREQ_SET_OFF_STAGE &&
                freq_case!=FREQ_SET_READ_ECHO && freq_case!=FREQ_SET_READ_LEASE)
                freq_refusal_writes=writes;
            if (freq_case==FREQ_SET_STALE_WRITE)
                return;
        }
        if (index==FREQ_SET_INDEX+1) {
            if ((freq_case>=FREQ_SET_WRONG_BYTE && freq_case<=FREQ_SET_STALE_BYTE) ||
                freq_case==FREQ_SET_CHATTER || freq_case==FREQ_SET_LATE ||
                freq_case==FREQ_SET_READ_ECHO || freq_case==FREQ_SET_READ_LEASE)
                freq_refusal_writes=writes;
            if (freq_case==FREQ_SET_CHATTER)
                ana[0x18/4]=0x2100e448;
            if (freq_case==FREQ_SET_LATE)
                ana[0x18/4]=0x2900e448;
            if (freq_case==FREQ_SET_READ_LEASE)
                grant_lost=true;
            if (freq_case==FREQ_SET_STALE_BYTE)
                return;
        }

        u8 *bank=slave==0x62 ? freq_rf : freq_sdm;
        assert(reg<(slave==0x62 ? ARRAY_SIZE(freq_rf) : ARRAY_SIZE(freq_sdm)));
        if (value&BIT(24)) {
            if (!(freq_case==FREQ_READBACK && index==1) &&
                !(freq_case==CAP_BAD_READ && reg==1 && slave==0x62))
                bank[reg]=(value>>16)&255;
            ana[1]=(freq_case==FREQ_ANA_BAD_ECHO && index==FREQ_CLEAR_INDEX) ||
                   (freq_case==FREQ_SET_BAD_ECHO && index==FREQ_SET_INDEX) ?
                   value^BIT(16) : value;
        } else {
            u8 byte=bank[reg];

            if (freq_case==FREQ_ANA_WRONG_BYTE && index==FREQ_CLEAR_INDEX+1)
                byte=0x28;
            if (freq_case==FREQ_SET_WRONG_BYTE && index==FREQ_SET_INDEX+1)
                byte=0x28;
            if (value==0x0762 && index<program_count)
                byte=freq_baseline();
            if (value==0x0762 && index>=program_count && index<final_start) {
                byte=freq_case==FREQ_TIMEOUT || freq_case==FREQ_PHASE_LATE ||
                     (freq_case==FREQ_SAMPLED_EDGE && !freq_polls) ? 0x84 : 0x86;
                freq_status[freq_polls++]=byte;
            }
            if (freq_case==FREQ_FINAL_SDM && index==final_start)
                byte^=1;
            if (freq_case==CAP_LOW && value==0x0762 && index>=final_start)
                byte=0x80;
            ana[1]=value | ((u32)byte<<16);
            if (freq_case==FREQ_SET_READ_ECHO && index==FREQ_SET_INDEX+1)
                ana[1]^=BIT(8);
        }
        freq_busy=true;
        return;
    }
    if (p.worker_rfpll && filter_logs) {
        static const u32 selectors[]={0xffff,0xffdf,0xffff,0xf7ff};
        unsigned reg=(value>>8)&255;

        ++writes;
        assert(!grant_lost && !sys[0x18/4] && model_tsens_clk==BIT(30));
        assert(ana[0]==0x002f0669 && ana[S31_ANA_CONF2/4]==0x2004);
        if (addr==ana+S31_ANA_CONF1/4) {
            assert(rfpll_selects<ARRAY_SIZE(selectors));
            assert(value==selectors[rfpll_selects++]);
            assert(rfpll_commands==(rfpll_selects<=2 ? 0 : rfpll_expected));
            if (rfpll_case!=RFPLL_RESTORE || rfpll_selects!=4)
                *(u32 *)addr=value;
            return;
        }

        assert(addr==ana+1 && ana[S31_ANA_CONF1/4]==0xffdf && rfpll_selects==2);
        assert(rfpll_commands<rfpll_expected);
        assert(value==rfpll_sequence[rfpll_commands++]);
        if (value&BIT(24)) {
            if (!(rfpll_case==RFPLL_INIT_READBACK && rfpll_commands==2) &&
                !(rfpll_case==RFPLL_FINAL_READBACK && rfpll_commands==rfpll_expected-1))
                rfpll_bank[reg]=(value>>16)&255;
            ana[1]=value;
        } else if (reg==14) {
            u8 status=rfpll_baseline;

            if (rfpll_commands>rfpll_poll_start) {
                assert(rfpll_waited && rfpll_observed<rfpll_polls);
                status=rfpll_status[rfpll_observed++];
                if (rfpll_case==RFPLL_STALE)
                    return;
            }
            ana[1]=value | ((u32)status<<16);
        } else {
            ana[1]=value | ((u32)rfpll_bank[reg]<<16);
        }
        rfpll_busy=true;
        return;
    }
    if (p.worker_filter && rc_logs) {
        static const u32 selectors[]={0xffff,0xfffb,0xffff,0xf7ff};
        unsigned reg=(value>>8)&255;

        ++writes;
        assert(!grant_lost && !sys[0x18/4] && model_tsens_clk==BIT(30));
        assert(ana[0]==0x002f0669 && ana[S31_ANA_CONF2/4]==0x2004);
        if (addr==ana+S31_ANA_CONF1/4) {
            assert(filter_selects<ARRAY_SIZE(selectors));
            assert(value==selectors[filter_selects++]);
            assert(filter_commands==(filter_selects<=2 ? 0 : filter_expected_count));
            if (filter_case!=FILTER_RESTORE || filter_selects!=4)
                *(u32 *)addr=value;
            return;
        }

        assert(addr==ana+1 && ana[S31_ANA_CONF1/4]==0xfffb && filter_selects==2);
        assert(filter_commands<filter_expected_count);
        assert(value==filter_sequence[filter_commands++]);
        if (filter_case==FILTER_STALE && filter_commands==1)
            return;
        if (value&BIT(24)) {
            if (filter_case!=FILTER_READBACK || filter_commands!=2)
                filter_bank[reg]=(value>>16)&255;
            ana[1]=value^((filter_case==FILTER_ECHO && filter_commands==2) ? BIT(16) : 0);
        } else {
            ana[1]=value | ((u32)filter_bank[reg]<<16);
        }
        filter_busy=true;
        return;
    }
    if (rc_case && measure_logs) {
        static const u32 sequence[] = {
            0x116b, 0x01f5116b, 0x116b, 0x0f6b, 0x010f0f6b, 0x0f6b,
            0x136b, 0x01e4136b, 0x136b, 0x0861, 0x01a50861, 0x0861,
            0x136b, 0x01e5136b, 0x136b, 0x116b, 0x136b, 0x116b,
            0x136b, 0x01e7136b, 0x136b, 0x146b, 0x0861, 0x01a10861,
            0x0861, 0x136b, 0x01e6136b, 0x136b
        };
        unsigned reg=(value>>8)&255, slave_id=value&255;
        unsigned char *data;

        ++writes;
        assert(!grant_lost && !sys[0x18/4] && model_tsens_clk==BIT(30));
        if (addr==ana+S31_ANA_CONF1/4) {
            assert(value==0xffff || value==0xfff7 || value==0xfeff || value==0xf7ff);
            assert(value!=ana[S31_ANA_CONF1/4]);
            if (rc_case!=RC_SELECTOR_DROP)
                ana[S31_ANA_CONF1/4]=value;
            return;
        }
        assert(addr==ana+1 && (slave_id==0x61 || slave_id==0x6b));
        assert(ana[0]==0x002f0669 && ana[S31_ANA_CONF2/4]==0x2004);
        assert(ana[S31_ANA_CONF1/4]==(slave_id==0x61 ? 0xfeff : 0xfff7));
        assert(rc_commands<ARRAY_SIZE(sequence));
        if (rc_case!=RC_PRESET)
            assert(value==sequence[rc_commands]);
        ++rc_commands;
        data=slave_id==0x61 ? &rc_gate : &rc_regs[reg];
        if (slave_id==0x61)
            assert(reg==8);
        else
            assert(reg==15 || reg==17 || reg==19 || reg==20);
        if (rc_case==RC_STALE && rc_commands==1)
            return;
        if (reg==20)
            assert(!(value&S31_ANA_WR) && rc_waited &&
                   (rc_gate&BIT(2)) && (rc_regs[19]&3)==3);
        if (value&S31_ANA_WR) {
            if (!(rc_case==RC_READBACK && rc_commands==2))
                *data=(value>>16)&255;
            ana[1]=value^((rc_case==RC_ECHO && rc_commands==2) ? BIT(16) : 0);
        } else {
            ana[1]=value | ((u32)*data<<16);
        }
        rc_busy=true;
        return;
    }
    if (tsens_case && partial_stores==13 && addr!=fe+0x86c/4) {
        ++writes;
        assert(!grant_lost && !sys[0x18/4] && !model_tsens_clk);
        assert(fe[0x1c/4]==0x80040000 && fe[0x894/4]==0x00100000);
        assert(pmu[0x208/4]==0xc0000000 && ana[0x18/4]==0x2900e448);
        if (tsens_setup<2) {
            assert(addr==ana+(tsens_setup ? 0x20 : 0x1c)/4);
            assert(value==(tsens_setup ? 0x2004 : 0xf7ff));
            ++tsens_setup;
            if (tsens_case!=TSENS_SELECTOR+tsens_setup-1)
                *(u32 *)addr=value;
            return;
        }
        unsigned step=tsens_commands++;
        assert(addr==ana && ana[0x1c/4]==0xf7ff && ana[0x20/4]==0x2004);
        assert(step<3 && value==(step==1 ? 0x01af0669 : 0x0669));
        if (tsens_case==TSENS_DROP+step)
            return;
        if (tsens_case==TSENS_GRANT+step)
            grant_lost=true;
        if (tsens_case==TSENS_DRIFT+step)
            ana[0x1c/4]^=1;
        if (tsens_case==TSENS_BUSY+step)
            tsens_busy=true;
        if (tsens_case==TSENS_PHASE)
            now_us+=400001;
        if (tsens_case==TSENS_LEASE)
            now=r.deadline_ms;
        if (step==1) {
            if (tsens_case!=TSENS_DROPPED_DATA)
                tsens_data=0xaf;
            ana[0]=value^(tsens_case==TSENS_WRONG_WRITE ? BIT(20) : 0);
        } else {
            ana[0]=value | ((tsens_data^(step==2 && tsens_case==TSENS_BAD_READBACK ?
                                         0x10 : 0))<<16);
        }
        return;
    }
    if (partial_case && master_stores==2) {
        unsigned step=partial_stores++;
        assert(step<ARRAY_SIZE(partial_offsets) && addr==fe+partial_offsets[step]/4);
        assert(value==partial_values[step] && p.worker_pwdet_fe_stores==partial_stores);
        assert(partial_passes==2*partial_stores);
        assert(!grant_lost && !sys[0x18/4] && fe[0x1c/4]==0x80040000);
        assert(slave_writes==2 && rf_stores==1 && adc_stores==2);
        *(u32 *)addr=value^(partial_case==PARTIAL_ECHO+step);
        ++writes;
        return;
    }
    assert(!p.worker_master_stores);
    if (p.worker_sw_timing && (addr==ana+0x24/4 || addr==ana+0x28/4)) {
        unsigned step=sw_stores++;
        assert(step<ARRAY_SIZE(sw_words) && addr==ana+sw_offsets[step]/4);
        assert(value==sw_words[step] && p.worker_sw_timing_pending);
        assert(pbus_stores==21 && group_logs==1 && rf_stores==1 &&
               !p.worker_pbus_pending && !p.worker_pbus_debug);
        assert(!grant_lost && !sys[0x18/4] && ana[0x2c/4]==0x42);
        ++writes;
        if (sw_case==SW_DROP+step)
            return;
        *(u32 *)addr=value;
        if (sw_case==SW_WRONG+step)
            *(u32 *)addr^=1;
        if (sw_case==SW_SIBLING+step)
            ana[(sw_offsets[step]^0x0c)/4]^=1;
        if (sw_case==SW_HW+step)
            ana[0x2c/4]^=1;
        if (sw_case==SW_GRANT+step)
            grant_lost=true;
        if (sw_case==SW_BUSY0+step)
            ana[0]|=S31_ANA_BUSY;
        if (sw_case==SW_BUSY1+step)
            ana[1]|=S31_ANA_BUSY;
        if (sw_case==SW_BURST+step)
            ana[0x14/4]^=BIT(1+(step%2));
        if (sw_case==SW_LOCAL+step)
            now_us+=200000;
        if (sw_case==SW_GLOBAL+step)
            now=r.deadline_ms-300;
        if (sw_case==SW_POWER+step)
            pmu[0x184/4]^=BIT(16);
        if (sw_case==SW_CLOCK+step)
            pmu[0x1d4/4]^=1;
        if (sw_case==SW_BB+step)
            sys[0x18/4]^=1;
        return;
    }
    assert(!p.worker_sw_timing_pending);
    if (p.worker_pbus_inverse && (addr==fe+0x884/4 || addr==fe+0x88c/4)) {
        unsigned step=pbus_stores++;
        assert(p.worker_pbus_pending && p.worker_rf_status_active && rf_stores==1);
        assert(!grant_lost && !pbus_busy_reads && !sys[0x18/4]);
        if (p.worker_pbus_group) {
            assert(step<ARRAY_SIZE(group_store_words));
            assert(addr==fe+(step==0 || step==19 ? 0x88c : 0x884)/4);
            assert(value==group_store_words[step]);
            if (group_case==GROUP_OK)
                group_store_checks[step]=checks;
            ++writes;
            if (group_case==GROUP_DROP+step)
                return;
            *(u32 *)addr=value;
            if (!step)
                fe[0x890/4]=0x40800a50;
            if (step==19)
                fe[0x890/4]=0x00800a50;
            if (step==20 && p.worker_sw_timing && sw_case==SW_SHORT)
                now=r.deadline_ms-(p.worker_bbpll_reg4?625:500);
            if (step==20 && p.worker_sw_timing && sw_case==SW_PRECHECK)
                ana[0x24/4]^=1;
            if (addr==fe+0x884/4 && (value & BIT(1)))
                pbus_busy_reads=2;
            if (step>=3 && step<=17 && step%2 &&
                group_case==GROUP_WRONG+(step-3)/2)
                fe[0x898/4+group_target_word[(step-3)/2]]^=1;
            if (!step && group_case==GROUP_CONFIG)
                fe[0x854/4]^=1;
            if (!step && group_case==GROUP_BB)
                sys[0x18/4]=BIT(1);
            return;
        }
        assert(step<ARRAY_SIZE(pbus_store_words));
        assert(addr==fe+pbus_store_offsets[step]/4 && value==pbus_store_words[step]);
        if (pbus_case==PBUS_OK)
            pbus_store_checks[step]=checks;
        ++writes;
        if (pbus_case==PBUS_DROP+step)
            return;
        *(u32 *)addr=value;
        if (step==1 || (step==0 && pbus_case!=PBUS_OLD_STATUS))
            fe[0x890/4]=0x40800a50;
        if (step==7 || (step==6 && pbus_case==PBUS_OLD_STATUS))
            fe[0x890/4]=0x00800a50;
        if (step==2 || step==4)
            pbus_busy_reads=2;
        if (!step && pbus_case==PBUS_BAD_STATUS)
            fe[0x890/4]^=BIT(29);
        if (!step && pbus_case==PBUS_CONFIG_DRIFT)
            fe[0x854/4]^=1;
        if (!step && pbus_case==PBUS_BB_DRIFT)
            sys[0x18/4]=BIT(1);
        return;
    }
    for(unsigned i=0;i<ARRAY_SIZE(pbus_offsets);i++)
        assert(addr!=fe+pbus_offsets[i]/4);
    if (addr==fe+0x448/4 && p.worker_adc_digital) {
        unsigned step=adc_stores++;
        assert(step<4 && adc_reads==2*(step+1));
        assert(rf_stores==1 && powered_step==6 && slave_writes==2);
        assert(p.worker_adc_digital_pending && !grant_lost);
        assert(ana[0x20/4]==4 && ana[S31_ANA_CONF1/4]==0xffed);
        assert(fe[0x448/4]==adc_words[step] && value==adc_words[step+1]);
        ++writes;
        if (adc_case!=ADC_DROP+step)
            fe[0x448/4]=value;
        if (adc_case==ADC_GRANT+step)
            grant_lost=true;
        if (adc_case==ADC_LOCAL+step)
            now_us+=101000; /* exceed the fixed 100 ms phase */
        if (adc_case==ADC_LEASE+step)
            now=r.deadline_ms;
        if (adc_case==ADC_DRIFT+step)
            ana[0x2c/4]^=1;
        return;
    }
    assert(addr!=fe+0x884/4 && addr!=fe+0x448/4 &&
           addr!=ana+0x24/4 && addr!=ana+0x28/4 && addr!=ana+0x2c/4);
    assert(addr!=fe+0x890/4 || !p.worker_rf_status_active);
    if (p.worker_rf_pwr && addr==pmu+0x184/4) {
        assert(p.worker_bias_m0_store_pending && p.worker_bias_bit1_attempted);
        assert(rf_dwelled && ana_commands==14 && slave[0]==0xaf && slave[1]==0x7f);
        assert(++rf_stores<=2);
        assert(value==(rf_stores==1 ? 0xffff0000 : 0));
        assert(rf_stores==1 || (rf_reads==2 && ana[S31_ANA_CONF1/4]==0xffed));
        if (!(rf_stores==1 ? rf_fault==RF_POWER_ON : rf_fault==RF_POWER_OFF))
            pmu[0x184/4]=value;
        if (rf_stores==1 && (rf_fault==RF_STATUS_TRANSITION || rf_fault==RF_STATUS_STICKY))
            ana[0x18/4]|=BIT(27);
        if (rf_stores==1 && rf_fault==RF_STATUS_OTHER)
            ana[0x18/4]|=BIT(26);
        if (rf_stores==2 && rf_fault==RF_STATUS_TRANSITION)
            ana[0x18/4]&=~BIT(27);
        if (rf_stores==1 && (rf_fault==RF_TIMING_OFF || rf_fault==RF_TIMING_OFF_OTHER ||
            rf_fault==RF_TIMING_DELAYED || rf_fault==RF_TIMING_STUCK || rf_fault==RF_TIMING_LOST_GRANT))
            ana[0x0c/4]|=BIT(24);
        if (rf_stores==2 && rf_fault!=RF_TIMING_DELAYED && rf_fault!=RF_TIMING_STUCK &&
            rf_fault!=RF_TIMING_LOST_GRANT)
            ana[0x0c/4]&=~BIT(24);
        if (rf_stores==2 && rf_fault==RF_TIMING_OFF_OTHER)
            ana[0x0c/4]^=BIT(25);
        if (p.worker_powered_reg4) {
            assert(rf_stores==1 || !powered_step || powered_step==6);
            if (rf_stores==1 && powered_case!=POWERED_NO_STATUS)
                ana[0x18/4]=0x2900e408;
            if (rf_stores==1)
                ana[0x0c/4]=powered_case==POWERED_NO_TIMING?0x06000000:0x07000000;
            if (rf_stores==2) {
                ana[0x18/4]=0x2100e408;
                assert(ana[0]==(powered_step?powered_result:final_initial));
                assert(ana[1]==0x005b0063 && ana[0x20/4]==4);
            }
        }
        if (rf_stores==1 && rf_fault==RF_CLOCK)
            pmu[0x1cc/4]^=1;
        ++writes;
        return;
    }
    if (p.worker_rf_pwr && model_vendor && ana_commands==14) {
        if (p.worker_powered_reg4_pending && rf_stores==1) {
            static const unsigned offsets[]={0x20,0x1c,0,0,0x1c,0x20};
            static const u32 words[]={0x204,0xff7d,0x0466,0x0466,0xffed,4};
            unsigned step=powered_step++;
            assert(step<ARRAY_SIZE(words) && value==words[step]);
            assert(addr==ana+offsets[step]/4 && ana[1]==0x005b0063);
            assert(ana[0x0c/4]==0x07000000 && ana[0x18/4]==0x2900e408);
            assert(ana[0x20/4]==(step?0x204:4) && !powered_logs);
            assert(ana[0x1c/4]==(step>=2 && step<=4?0xff7d:0xffed));
            assert(sw_stores==8 && pbus_stores==21 && slave_writes==2);
            ++writes;
            if (offsets[step] && powered_case==POWERED_DROP+(step<2?step:step-2))
                return;
            *(u32 *)addr=offsets[step]?value:powered_result;
            if (!offsets[step] && powered_case==POWERED_BUSY+step-2)
                ana[0]|=S31_ANA_BUSY;
            if (!offsets[step] && powered_case==POWERED_ECHO+step-2)
                ana[0]^=BIT(8);
            if (powered_case==POWERED_INCONSISTENT && step==3)
                ana[0]^=BIT(16);
            if (powered_case==POWERED_TIMING+step)
                ana[0x0c/4]^=BIT(24);
            if (powered_case==POWERED_GRANT+step)
                grant_lost=true;
            if (powered_case==POWERED_LOCAL+step)
                now_us+=120000;
            if (powered_case==POWERED_SESSION+step)
                now=r.deadline_ms;
            if (powered_case==POWERED_SDM+step)
                ana[1]^=BIT(16);
            if (powered_case==POWERED_PBUS+step)
                fe[0x854/4]^=1;
            if (powered_case==POWERED_SW+step)
                ana[0x24/4]^=1;
            return;
        }
        if (addr==ana+S31_ANA_CONF1/4 && (value==0xffed || value==0xffbd)) {
            assert(rf_stores==(value==0xffed ? 1 : 2));
            ana[S31_ANA_CONF1/4]=value;
            if (value==0xffed && rf_fault==RF_TIMING)
                ana[0x0c/4]^=BIT(24);
            rf_selector_restored=value==0xffbd;
            ++writes;
            return;
        }
        if (addr==ana+1 && value==0x0063) {
            assert(rf_stores==1 && ana[S31_ANA_CONF1/4]==0xffed && ++rf_reads<=2);
            ana[1]=(rf_fault==RF_BAD_SDM || (rf_fault==RF_UNSTABLE_SDM && rf_reads==2))
                   ? 0x005a0063 : 0x005b0063;
            if (rf_fault==RF_GRANT)
                grant_lost=true;
            if (rf_fault==RF_EXPIRED)
                now=r.deadline_ms;
            if (rf_fault==RF_BUSY)
                ana[1]|=S31_ANA_BUSY;
            ++writes;
            return;
        }
        if (addr==ana+1 && value==0x016a) {
            assert(rf_selector_restored && rf_reads==2 && !pmu[0x184/4]);
            ana[1]=rf_fault==RF_BIAS_LATCH ? 0x0077016a : 0x007f016a;
            ++writes;
            return;
        }
    }
    if (p.worker_bbpll_reg4 && value==0x0466) {
        unsigned read=reg4_reads++;
        assert(read<2 && addr==ana && final_step==7);
        assert(!pmu[0x184/4] && ana[0x1c/4]==0xff7d && ana[0x20/4]==0x204);
        assert(ana[0]==(read?0x00a90466:
                       powered_step?powered_result:final_initial));
        assert(ana[1]==(final_case==FINAL_VARIATION?final_varied_results[1]:final_result));
        assert(sw_stores==8 && ana[0x24/4]==0x42 && ana[0x28/4]==0x42 &&
               ana[0x2c/4]==0x42 && ana[0x18/4]==0x2100e408);
        assert(p.bbpll_route_attempted && p.worker_bias_m0_store_pending && !reg4_logs);
        ana[0]=0x00a90466;
        if (reg4_case==REG4_ECHO+read)
            ana[0]^=BIT(8);
        if (reg4_case==REG4_BUSY+read)
            ana[0]|=S31_ANA_BUSY;
        if (reg4_case==REG4_GRANT+read)
            grant_lost=true;
        if (reg4_case==REG4_SESSION+read)
            now=r.deadline_ms;
        if (reg4_case==REG4_LOCAL+read)
            now_us+=200000;
        if (reg4_case==REG4_CONTEXT+read)
            ana[0x2c/4]^=1;
        if (reg4_case==REG4_INCONSISTENT && read==1)
            ana[0]^=BIT(16);
        ++writes;
        return;
    }
    if (p.worker_rf_pwr && model_vendor && ana_commands==24 && final_step<FINAL_OPS) {
        static const u32 values[]={0x2d,0xff7d,0x0866,0x0866,0x2d,0x204,
                                   0xff7d,0x0866,0x0866,0x2d,4};
        static const unsigned offsets[]={S31_ANA_CONF1,S31_ANA_CONF1,4,4,
            S31_ANA_CONF1,S31_ANA_CONF2,S31_ANA_CONF1,0,0,S31_ANA_CONF1,S31_ANA_CONF2};
        unsigned step=final_step++;
        assert(step<ARRAY_SIZE(values) && value==values[step] && addr==ana+offsets[step]/4);
        assert(!pmu[0x184/4] && slave_writes==4 && slave[0]==0x77 && slave[1]==0x77);
        assert(p.worker_bias_m0_store_pending && p.worker_bias_bit1_attempted);
        assert(p.bbpll_route_attempted==(step>=5));
        assert(p.held_ana[S31_ANA_OBS_CTRL0]==final_initial && p.bbpll_compare_latch[0]==final_initial);
        assert(p.held_ana[S31_ANA_OBS_CTRL1]==final_initial && p.bbpll_compare_latch[1]==final_initial);
        if (offsets[step]==S31_ANA_CONF2)
            assert(ana[S31_ANA_CONF1/4]==0x2d);
        if (value==0x0866) {
            assert(ana[S31_ANA_CONF1/4]==0xff7d);
            assert(ana[S31_ANA_CONF2/4]==(step<5?4u:0x204u));
            *(u32 *)addr=final_result;
            if (final_case==FINAL_VARIATION) {
                unsigned index=0;
                while (final_command_steps[index]!=step)
                    ++index;
                *(u32 *)addr=final_varied_results[index];
            }
            if (final_case==FINAL_SLOW_CHECKS || final_case==FINAL_LATE_COMPLETION) {
                final_poll_addr=addr;
                final_ready_us=now_us+260;
            }
        } else {
            *(u32 *)addr=value;
            if (offsets[step]==S31_ANA_CONF1)
                ana[0x0c/4]=value==0x2d?0x06000000:0x07000000;
        }
        if (p.worker_bbpll_reg4) {
            if (reg4_case==REG4_EXTENDED && step==6)
                now_us+=151000;
            if (reg4_case==REG4_PRECHECK && step==6)
                ana[0]|=S31_ANA_BUSY;
            if (reg4_case==REG4_HEALTH && step==7)
                ana[0]^=BIT(23);
            if (reg4_case==REG4_RESTORE && step==10)
                ana[0x20/4]^=BIT(9);
        }
        if (final_case==FINAL_WINDOW && step==10)
            now_us+=150000;
        if (final_case>=FINAL_FIXED_CASES && final_case<FINAL_COMMAND_CASES &&
            (final_case-FINAL_FIXED_CASES)%FINAL_OPS==step) {
            unsigned fault=(final_case-FINAL_FIXED_CASES)/FINAL_OPS;
            switch (fault) {
            case FINAL_GRANT: grant_lost=true; break;
            case FINAL_EXPIRY: now=r.deadline_ms; break;
            case FINAL_POWER: pmu[0x184/4]=1; break;
            case FINAL_CLOCK0: case FINAL_CLOCK1: case FINAL_CLOCK2: case FINAL_CLOCK3:
                pmu[0x1c8/4+fault-FINAL_CLOCK0]^=1;
                break;
            case FINAL_OTHER_LATCH: ana[step<5?0:1]^=BIT(16); break;
            case FINAL_TIMING: ana[0x0c/4]^=BIT(25); break;
            case FINAL_WRITE: *(u32 *)addr^=BIT(0); break;
            default: assert(0);
            }
        }
        if (final_case>=FINAL_COMMAND_CASES && final_case<RF_FAULT_COUNT-RF_FINAL_CASES) {
            unsigned fault=final_case-FINAL_COMMAND_CASES;
            if (step==final_command_steps[fault%FINAL_COMMANDS]) {
                static const u32 flips[]={ [FINAL_BUSY]=S31_ANA_BUSY, [FINAL_WR]=S31_ANA_WR,
                    [FINAL_RESERVED]=BIT(26), [FINAL_UDF]=BIT(20), [FINAL_OVF]=BIT(21),
                    [FINAL_END]=BIT(22), [FINAL_LOCK]=BIT(23) };
                *(u32 *)addr^=flips[fault/FINAL_COMMANDS];
            }
        }
        ++writes;
        return;
    }
    if(model_ana && (addr==ana+S31_ANA_CONF1/4 || addr==ana+1)) {
        static const u32 read_sequence[]={0xffbd,0x006a,0x006a,0x016a,0x016a,
                                          0x2d,0xff7d,0x0866,0x2d};
        static const u32 trial_sequence[]={
            0xffbd,0x006a,0x006a,0x016a,0x016a,
            0x0177006a,0x006a,0x006a,0x016a,0x016a,
            0x0177016a,0x006a,0x006a,0x016a,0x016a,
            0x2d,0xff7d,0x0866,0x2d,
        };
        static const u32 vendor_sequence[]={
            0xffbd,0x006a,0x006a,0x016a,0x016a,
            0x01af006a,0x006a,0x006a,0x016a,0x016a,
            0x017f016a,0x006a,0x006a,0x016a,0x016a,
            0x0177016a,0x006a,0x006a,0x016a,0x016a,
            0x0177006a,0x006a,0x006a,0x016a,0x016a,
            0x2d,0xff7d,0x0866,0x2d,
        };
        const u32 *sequence=model_vendor?vendor_sequence:model_trial?trial_sequence:read_sequence;
        unsigned count=model_vendor?ARRAY_SIZE(vendor_sequence):model_trial?ARRAY_SIZE(trial_sequence):ARRAY_SIZE(read_sequence);
        assert(ana_writes<count);
        u32 expected=sequence[ana_writes];
        if(model_bit1 && ana_writes==5) expected=model_control?0x0177016a:0x017f016a;
        assert(value==expected);
        if(model_vendor && (value&S31_ANA_WR))
            assert(p.worker_bias_m0_store_pending && p.worker_bias_bit1_attempted);
        if(p.worker_bias_m0_test && (value&S31_ANA_WR))
            assert(p.worker_bias_m0_store_pending && slave[0]==0x77 &&
                   slave[1]==(model_bit1 && slave_writes && !model_control?0x7f:0x77));
        if(model_bit1 && (value&S31_ANA_WR))
            assert(p.worker_bias_bit1_attempted && slave[0]==0x77 &&
                   slave[1]==(slave_writes && !model_control?0x7f:0x77));
        assert((addr==ana+1)==(value!=0xffbd && value!=0x2d && value!=0xff7d));
        ++ana_writes;
        ++writes;
        if(addr!=ana+1) {
            ana[S31_ANA_CONF1/4]=value;
            ana[0x0c/4]=value==0x2d?0x06000000:0x07000000;
            if(ana_writes==1 && master0_pre_store_at==1)
                ana[0]^=BIT(16);
            if(bias_fault==BIAS_FINAL && ana_writes==count)
                ana[0x08/4]^=1;
            return;
        }
        ++ana_commands;
        if(model_trial) {
            unsigned reg=(value>>8)&1;
            assert(ana[S31_ANA_CONF1/4]==(value==0x0866?0xff7d:0xffbd));
            if(value&S31_ANA_WR) {
                slave[reg]=(value>>16)&0xff;
                ++slave_writes;
                ana[1]=value;
            } else {
                ana[1]=value | ((value==0x0866?0xc1:slave[reg])<<16);
            }
            if(ana_commands==trial_fault_at) {
                switch(bias_fault) {
                case BIAS_ECHO: ana[1]^=BIT(16);break;
                case BIAS_BUSY: ana[1]|=S31_ANA_BUSY;break;
                case BIAS_LATE: now_us+=10001;break;
                case BIAS_REPEAT: slave[reg]^=1;ana[1]^=BIT(16);break;
                case BIAS_GRANT: grant_lost=true;break;
                case BIAS_DEADLINE: now=r.deadline_ms;break;
                case BIAS_MARGIN: now=r.deadline_ms-11;break;
                case BIAS_BBPLL: ana[1]^=BIT(16);break;
                case BIAS_CLOCK: fe[0x400/4]^=1;break;
                case BIAS_POWER: pmu[0x1c/4]^=1;break;
                case BIAS_ROUTE: ana[S31_ANA_CONF2/4]^=1;break;
                case BIAS_MASTER0_DRIFT: ana[0]^=BIT(16);break;
                case BIAS_PERIF_POWER: pmu[0x208/4]^=BIT(31);break;
                default: assert(false);
                }
            }
            return;
        }
        assert(!(value&S31_ANA_WR));
        ana[1]=value | (value==0x0866?0x00c10000:value==0x006a?0x005a0000:0x00a50000);
        if(ana_commands==1 && bias_fault==BIAS_LATE) now_us+=10001;
        if(ana_commands==1 && bias_fault==BIAS_PERIF_POWER) pmu[0x208/4]^=BIT(31);
        if(ana_commands==1 && bias_fault==BIAS_MASTER0_DRIFT) ana[0]^=BIT(16);
        if(ana_commands==5 && bias_fault==BIAS_FINAL_DATA) ana[1]^=BIT(16);
        if(ana_commands==1 && bias_fault==BIAS_ECHO) ana[1]^=1;
        if(ana_commands==1 && bias_fault==BIAS_BUSY) ana[1]|=S31_ANA_BUSY;
        if(ana_commands==2 && bias_fault==BIAS_REPEAT) ana[1]^=BIT(16);
        if(ana_commands==1 && bias_fault==BIAS_DEADLINE) now=r.deadline_ms;
        if(ana_commands==1 && bias_fault==BIAS_GRANT) grant_lost=true;
        if(ana_commands==1 && bias_fault==BIAS_BURST) ana[0x14/4]|=BIT(1);
        if(ana_commands==5 && bias_fault==BIAS_BBPLL) ana[1]^=BIT(23);
        return;
    }
    assert((addr==fe+0x400/4 && (value==0x187 || value==0x1e7)) || (addr==&bb80 && (value==0 || value==U32_MAX)) || (addr==fe+0x800/4 && (value==0x100 || value==0x104 || value==1 || value==5 || value==7)) || (addr==sys+0x18/4 && value==0) || (addr==lp+0x28/4 && value==39) ||
           (addr==fe+0x890/4 && (value==0x00800050 || value==0x00800850 ||
                               value==0x00800a50 || value==0x00800250)) ||
           (addr==fe+0x1c/4 && (value==0 || value==BIT(18) ||
                               value==(BIT(31)|BIT(18)) || value==BIT(31))));
    ++writes;*(u32*)addr=addr==&bb80?value&bb_write_mask:value;
}
#define readl_poll_timeout(addr, value, cond, delay, limit) ({ \
    unsigned probe; \
    assert((delay)==1 && (limit)==10000); \
    for(probe=0;probe<(limit);probe++) { \
        (value)=readl(addr); \
        if(cond) break; \
    } \
    probe==(limit)?-ETIMEDOUT:0; \
})
static void udelay(unsigned usec){
    assert(usec==1 || usec==2 || (d75_case && usec==8));++delay_calls;now_us+=usec;
    if (p.worker_rf_pwr && rf_stores==2 && !rf_selector_restored &&
        (rf_fault==RF_TIMING_DELAYED || rf_fault==RF_TIMING_LOST_GRANT)) {
        if (++rf_off_wait==3) {
            if (rf_fault==RF_TIMING_DELAYED) ana[0x0c/4]&=~BIT(24);
            else grant_lost=true;
        }
    }
}
static void usleep_range(unsigned min,unsigned max)
{
    if (window_active()) {
        assert(min==200000 && max==201000 && !window_hold++ && window_stores==1);
        now_us+=min;
        switch (window_raw_candidate() ? WIN_WRITEBACK : window_case) {
        case WIN_WRITEBACK:
            s31_rx_dma_put_word(dma_block,(64U<<14)|2216);
            dma_block[S31_RX_DMA_DESC_BYTES+7]=0x5a;
            mac_regs[2]=0xdeadbeef;
            break;
        case WIN_INVERSE_GRANT: grant_lost=true; break;
        case WIN_INVERSE_TIME: now_us+=4000000; break;
        case REL_TX_FIELD:
        case WIN_FE: fe[0x890/4]^=BIT(11); break;
        case REL_TX_CLOCK: fe[0x890/4]^=BIT(16); break;
        case REL_PA: fe[0x8a4/4]^=BIT(9); break;
        case REL_TX_INVENTORY: iso_regs[0]^=1; break;
        case REL_DAC_CLOCK: sys[0x14/4]^=BIT(21); break;
        case WIN_TX: iso_regs[0]^=1; break;
        case WIN_TX_CLOCK: fe[0x890/4]^=BIT(16); break;
        case WIN_PA: fe[0x8a4/4]^=BIT(9); break;
        case WIN_BAD_BUF: s31_rx_dma_put_word(dma_block+4,0xffffffff); break;
        case WIN_BAD_NEXT: s31_rx_dma_put_word(dma_block+8,0xffffffff); break;
        case WIN_BAD_SIZE: dma_block[0]^=1; break;
        case WIN_BAD_LENGTH: s31_rx_dma_put_word(dma_block,(2217U<<14)|2216); break;
        }
        return;
    }
    if (joint_active()) {
        assert(joint_raw==2 && joint_stores==20);
        switch (joint_case) {
        case JOINT_CTRL: mac_regs[0]^=BIT(31); break;
        case JOINT_BASE: mac_regs[1]^=BIT(2); break;
        case JOINT_CLOCK: sys[0x14/4]^=BIT(21); break;
        case JOINT_QUEUE: clock_mac_regs[0]^=1; break;
        case JOINT_PA: fe[0x8a4/4]^=BIT(9); break;
        case JOINT_TX_CLOCK: fe[0x890/4]^=BIT(16); break;
        case JOINT_AGC: rx_agc[0x2c/4]^=BIT(23); break;
        case JOINT_EXPIRE: now_us+=4000000; break;
        case JOINT_LEASE: now=r.deadline_ms; break;
        }
    }
    if (analog_rx_case && rx_logs) {
        assert(min==100000 && max==101000 && (joint_active() ? joint_raw : analog_rx_raw)==2);
        assert((joint_active() ? joint_stores : analog_rx_stores)==(p.worker_rx_noise ? 24 : 20) &&
               fe[0x890/4]==(joint_case==JOINT_TX_CLOCK && joint_active() ? 0x4081ca50 : 0x4080ca50));
        assert(fe[0x894/4]==0x00131200 && !fe[0x898/4] && !fe[0x89c/4]);
        assert(fe[0x8a0/4]==0x01017e00 &&
               fe[0x8a4/4]==(joint_case==JOINT_PA && joint_active() ? 0x00040200 : 0x00040000));
        now_us+=analog_rx_case==RX_ANALOG_LATE ? 1750000 : min;
        return;
    }
    if (active_case && rx_logs) {
        assert(min==20000 && max==21000 && active_stores==4);
        now_us+=min;
        if (active_case==ACTIVE_GRANT)
            grant_lost=true;
        if (active_case==ACTIVE_LEASE)
            now=r.deadline_ms;
        if (active_case==ACTIVE_PHASE)
            now_us+=250000;
        return;
    }
    if (measure_case && measure_stores>=5 && min>=300) {
        unsigned sample=measure_sleeps++;

        assert(sample<8);
        assert(sample ? min==1000 && max==1100 : min==300 && max==400);
        now_us+=min;
        if (measure_case==MEASURE_PRE_READ+sample)
            grant_lost=true;
        if (measure_case==MEASURE_LP_DRIFT && sample==2)
            model_tsens_clk|=BIT(31);
        if (measure_case==MEASURE_DEADLINE && sample==2)
            now_us+=400000;
        return;
    }
    if (p.worker_rfpll_freq && rfpll_logs) {
        assert(min==20 && max==30);
        assert(freq_commands==FREQ_PROGRAM_COUNT+(freq_waits ? 2*freq_waits-1 : 0));
        ++freq_waits;
        if (freq_case==FREQ_SET_OFF_STAGE) {
            ana[0x18/4]=0x2100e448;
            freq_refusal_writes=writes;
        }
        now_us+=freq_case==FREQ_PHASE_LATE && freq_waits==2 ? 7500000 : min;
        return;
    }
    if (p.worker_rfpll && filter_logs) {
        assert(min==20 && max==30 && !rfpll_waited);
        assert(rfpll_commands==rfpll_poll_start && (rfpll_bank[15]&0x60)==0x20);
        rfpll_waited=true;
        now_us+=rfpll_case==RFPLL_PHASE_LATE ? 5000000 : min;
        return;
    }
    if (rc_case && measure_logs) {
        assert(min==100 && max==150 && !rc_waited && (rc_regs[19]&3)==3);
        rc_waited=true;
        now_us+=min;
        return;
    }
    assert(p.worker_rf_pwr && min==100 && max==150 && !pmu[0x184/4]);
    rf_dwelled=true;
    now_us+=min;
    if (rf_fault==RF_PAUSE_DRIFT)
        pmu[0x1d4/4]^=1;
    if (rf_fault==RF_STATUS_EARLY)
        ana[0x18/4]|=BIT(27);
}
static int s31_runtime_fe_sample(struct s31_prepared_bench *x,u32 *sample)
{
    if(s31_runtime_verify(x->runtime))return -EIO;
    sample[0]=fe[0x1c/4];sample[1]=fe[0x28/4];sample[2]=readl(fe+0x890/4);
    if(sample[2]!=readl(fe+0x890/4))return -EIO;
    return s31_runtime_verify(x->runtime);
}
#define s31_prepared_ana_sample actual_ana_sample
""" + ana_sample + ana_reference + r"""
#undef s31_prepared_ana_sample
static int s31_prepared_ana_sample(struct s31_prepared_bench *x,u32 *sample)
{
if (model_ana) {
    if (final_case==FINAL_SLOW_CHECKS && final_step && final_step<FINAL_OPS &&
        ana[S31_ANA_CONF1/4]==0xff7d)
        now_us+=3400;
    /* A fresh healthy nibble is allowed; drift AFTER its completion is not. */
    if (p.worker_bbpll_reg4 && reg4_case==REG4_LATCH && final_step==8)
        ana[0]^=BIT(16);
    return actual_ana_sample(x,sample);
}
memcpy(sample,x->held_ana,sizeof(x->held_ana));if(ana_drift)sample[0]^=1;return s31_runtime_verify(x->runtime);}
static bool schedule_delayed_work(struct work_struct *work,unsigned long delay)
{assert(work==&p.expiry && delay);return true;}
static int s31_runtime_expire(struct s31_runtime *runtime,u64 generation,u64 ms)
{assert(runtime==&r && generation==p.expiry_generation && ms>=r.deadline_ms);return 0;}
static void s31_runtime_fe_log(struct s31_prepared_bench *bench,const char *tag,u32 *sample)
{assert(bench==&p && !strcmp(tag,"expiry") && sample);}
static void reset(void)
{
    memset(&r,0,sizeof(r));memset(&w,0,sizeof(w));
    p.worker_bias_read=p.worker_bias_test=p.worker_bias_bit1=p.worker_bias_ctrl=p.worker_bias_bit1_attempted=false;
    model_ana=model_trial=model_bit1=model_control=grant_lost=false;
    p.worker_bias_vendor=p.worker_bias_m0_test=p.worker_bias_m0_store_pending=false;
    model_vendor=p.worker_rf_pwr=p.worker_rf_status_active=rf_dwelled=rf_selector_restored=false;
    rf_fault=RF_OK;
    sw_case=sw_stores=0;
    reg4_case=reg4_reads=reg4_logs=0;
    powered_case=powered_step=powered_logs=0;
    powered_result=0x00630466;
    p.worker_powered_reg4=p.worker_powered_reg4_pending=false;
    p.worker_adc_digital=p.worker_adc_digital_pending=false;
    adc_case=adc_stores=adc_reads=adc_logs=0;
    p.worker_master_trial=false;
    p.worker_pwdet_fe_inventory=p.worker_pwdet_fe_partial=false;
    p.worker_analog_inventory=p.worker_tsens_dac=false;
    p.worker_rc=p.worker_filter=p.worker_rfpll=p.worker_rfpll_freq=false;
    p.freq_ana_state=S31_FREQ_ANA_STRICT;
    p.freq_ana_observed=p.freq_ana_verified=p.freq_ana_command=0;
    p.freq_ana_phase=p.freq_ana_boundary=NULL;
    freq_case=freq_logs=freq_commands=freq_selects=freq_polls=freq_waits=cap_logs=0;
    p.worker_rfpll_cap=p.worker_post_cap=false;
    post_case=post_writes=post_reads=post_fe_writes=post_logs=0;
    sar2_case=sar2_commands=sar2_selects=sar2_logs=0;
    sar2_code=0xa0;
    sar2_init=0x44;
    p.worker_sar2_xtal=p.worker_rx_bootstrap=false;
    p.worker_rx_active=p.worker_rx_clock_on=false;
    rx_case=rx_stores=rx_logs=0;
    active_case=active_stores=active_logs=0;
    p.rx_dma_capacity=S31_RX_DMA_BUF_SIZE;
    p.worker_rx_analog=p.worker_rx_noise=p.worker_rx_dma=p.worker_mac_rx=false;
    p.worker_mac_policy=p.worker_mac_tx=p.worker_mac_response=false;
    p.worker_mac_clock=p.worker_mac_rx_survey=false;
    survey_reads=0;
    p.worker_mac_on_base=p.worker_mac_on_rx_analog=p.worker_rfpll_ch7=false;
    joint_case=joint_stores=joint_raw=joint_checks=joint_summary=0;
    joint_event_reads=0;
    state_case=state_claims=state_maps=state_reads=state_logs=state_summary=state_event_reads=0;
    state_stopped=p.worker_mac_on_rx_state=false;
    reload_case=reload_claims=reload_maps=reload_format_reads=reload_stores=0;
    reload_store_logs=reload_word_logs=reload_summary=reload_ctrl_reads=reload_raw_reads=0;
    reload_rmbs=reload_wmbs=0;
    p.worker_mac_on_rx_reload=p.worker_mac_on_rx_format=p.worker_mac_on_rx_enable=false;
    enable_case=enable_stores=enable_store_logs=enable_words=enable_summary=0;
    p.worker_mac_on_rx_window=p.worker_mac_rx_format_d92=false;
    p.worker_mac_rx_beacon_reload_d93=false;
    d93_case=d92_stores=0;
    p.worker_mac_on_rx_release=false;
    p.worker_mac_on_rx_sniffer=false;
    sniffer_case=sniffer_logs=sniffer_stores=sniffer_verified=sniffer_reads=0;
    survey_regs[2]=sniffer_words[0];
    release_logs=release_stores=release_verified=0;
    d75_case=d75_bb_stores=d75_lp_stores=d75_timg_reads=d75_mpdu_reads=0;
    d78_case=d78_reads=d78_logs=0;
    d78_claimed=d78_mapped=p.worker_mac_on_rx_d78=false;
    d75_saw_split=false;
    d75_mpdu_claimed=d75_mpdu_mapped=false;
    p.worker_mac_on_rx_d71=p.worker_mac_on_rx_d72=p.worker_mac_on_rx_d73=false;
    p.worker_mac_on_rx_d74=p.worker_mac_on_rx_d75=p.worker_mac_on_rx_phy_snapshot=false;
    p.worker_mac_on_rx_lp_route=p.worker_mac_on_rx_lp_root=false;
    p.mac_rx_wifipwr_on=p.mac_rx_d73_coex_on=p.d73_uncertain=false;
    p.journal.check=NULL;
    b.timg0=NULL;
    window_case=window_analog=window_stores=window_logs=window_wmbs=0;
    window_reads=window_hold=window_summary=window_raw=0;
    p.worker_mac_on_tx_isolation=false;
    iso_case=iso_claims=iso_maps=iso_reads=iso_words=iso_summary=0;
    enable_wmbs=enable_rmbs=enable_cursor_reads=enable_post_reload_reads=0;
    enable_started=false;
    prep_attempts=prep_logs=prep_summary=0;
    memset(reload_regs,0,sizeof(reload_regs));
    reload_regs[1]=0x00280100;
    p.mac_on_base_attempted=p.mac_on_base_verified=0;
    base_case=base_stores=base_store_logs=base_rmbs=base_wmbs=0;
    p.mac_clock_attempted=p.mac_clock_verified=0;
    clock_case=clock_stores=clock_claims=clock_maps=clock_store_logs=clock_word_logs=clock_summary_logs=0;
    clock_active=false;
    memset(clock_reads,0,sizeof(clock_reads));
    memset(clock_observed,0,sizeof(clock_observed));
    memcpy(clock_mac_regs,clock_mac_expected,sizeof(clock_mac_regs));
    tx_case=response_case=0;
    tx_phase=response_phase=false;
    mac_case=mac_claims=mac_maps=mac_reads=mac_stores=mac_logs=0;
    policy_case=policy_reads=policy_ctrl_reads=policy_next=policy_word_logs=policy_summary_logs=0;
    policy_claimed=policy_mapped=policy_started=false;
    memset(mac_regs,0,sizeof(mac_regs));
    dma_allocs=dma_frees=0;
    analog_rx_noise_logs=0;
    memset(&p.rx_pbus,0,sizeof(p.rx_pbus));
    analog_rx_case=analog_rx_stores=analog_rx_logs=analog_rx_raw=analog_rx_busy=0;
    rx_noise[0]=0x1356;
    rx_noise[1]=0x2468;
    b.rx_noise[0]=rx_noise;
    b.rx_noise[1]=rx_noise+1;
    for (unsigned i=0;i<ARRAY_SIZE(rx_agc);i++)
        rx_agc[i]=0x92222345;
    rx_agc[0x02c/4]=0x1256a501;
    rx_bb[0]=0xa7334567;
    rx_bb[(0x78-4)/4]=0x30000001;
    rx_fe=0xabc12340;
    b.rx_agc=rx_agc;
    b.rx_bb=rx_bb;
    b.rx_bb_a4=&rx_bb_a4;
    b.rx_fe=&rx_fe;
    b.cmd_ram=post_ram;
    b.fe_update=post_fe;
    post_fe[0]=0x88003421;
    post_fe[1]=0xa0001200;
    freq_busy=false;
    freq_refusal_writes=freq_ana_fault_logs=freq_ana_samples=freq_edge_logs=0;
    memcpy(freq_rf,(u8[16]){[0]=0x68,[2]=0x40,[5]=0x99,[7]=0x86,
                           [11]=0x44,[12]=0x7d,[15]=0x73},sizeof(freq_rf));
    memcpy(freq_sdm,(u8[]){0xa8,0,0,0,0x3b,0,0xe0},sizeof(freq_sdm));
    rfpll_case=rfpll_commands=rfpll_expected=rfpll_selects=rfpll_logs=0;
    rfpll_observed=0;
    rfpll_busy=rfpll_waited=false;
    memset(rfpll_bank,0,sizeof(rfpll_bank));
    filter_case=filter_commands=filter_expected_count=filter_selects=filter_logs=filter_changed=0;
    filter_busy=false;
    s31_owner_dev=p.dev=NULL;
    rc_case=rc_commands=rc_logs=0;
    rc_busy=rc_waited=rc_hart_lost=false;
    rc_gate=0xa1;
    rc_regs[15]=0xe7;
    rc_regs[17]=0xc5;
    rc_regs[19]=0xc0;
    rc_regs[20]=0xb7;
    tsens_case=tsens_setup=tsens_commands=tsens_logs=0;
    measure_case=measure_stores=measure_reads=measure_logs=0;
    measure_sleeps=measure_samples=measure_bank_reads=0;
    b.tsens=NULL;
    tsens_busy=false;
    tsens_data=0xa2;
    analog_case=analog_reads=analog_logs=0;
    b.lp_aon=NULL;
    p.worker_pwdet_fe_stores=partial_case=partial_stores=partial_logs=partial_passes=0;
    inventory_case=inventory_passes=inventory_logs=inventory_next=0;
    fe[0x810/4]=0x11223344;
    p.worker_master_stores=master_case=master_stores=master_reads=master_logs=0;
    fe[0x448/4]=adc_words[0];
    p.worker_bbpll_reg4=false;
    p.worker_sw_timing=p.worker_sw_timing_pending=false;
    p.worker_rf_observe=p.worker_pbus_read=p.worker_pbus_inverse=p.worker_pbus_group=false;
    group_case=group_logs=0;
    p.worker_pbus_pending=p.worker_pbus_debug=false;
    pbus_case=pbus_stores=pbus_busy_reads=0;
    pbus_deadline_injected=false;
    fe[0x884/4]=0;
    observation_case=OBS_DISABLED;
    observation_reads=pbus_reads=pbus_logs=0;
    rf_stores=rf_reads=rf_off_wait=final_step=final_success_logs=0;
    final_poll_addr=NULL;
    final_diagnostic[0]='\0';
    final_case=UINT32_MAX/2;
    final_initial=final_result=0x00c10866;
    p.bbpll_route_attempted=false;
    pmu[0x184/4]=0;
    pmu[0x1c8/4]=0x91580002;
    pmu[0x1cc/4]=pmu[0x1d0/4]=U32_MAX;
    pmu[0x1d4/4]=0x33330000;
    p.runtime_bbpll_m0=false;p.bbpll_compare_latch[0]=p.bbpll_compare_latch[1]=0;
    ana_writes=ana_commands=slave_writes=trial_fault_at=master0_pre_store_at=0;bias_fault=BIAS_OK;
    slave[0]=slave[1]=0x77;
    w.tgid=&tg;current=&tg;privileged=true;s31_icg_bench_fault=false;
    p.worker_write=true;p.worker_bb_checked=false;p.worker_fe_off=true;p.worker_fe_stage=0;p.worker_freq=true;p.worker_freq_stage=0;ana_drift=false;p.worker_xtal=true;p.worker_xtal_checked=false;p.worker_rf=true;p.worker_rf_attempted=false;p.worker_clock=true;p.worker_clock_seen=false;p.worker_fe_clock=true;p.worker_fe_clock_attempted=false;p.worker_clock_pair=true;p.worker_data_attempted=false;p.worker_bb80_attempted=false;bb80=0x1234;bb_write_mask=U32_MAX;fe[0x400/4]=0;pmu[0x1c/4]=0x10000000;pmu[0x208/4]=p.ana_power_expected=0x40000000;ana[0x18/4]=0xe408;p.worker_rf_saved=0;fe[0x800/4]=0x100;p.xtal=40;lp[0x28/4]=39;
    p.held_fe[0]=p.held_fe[1]=fe[0x1c/4]=fe[0x28/4]=0;p.held_fe[2]=fe[0x890/4]=0x00800050;
    sys[0x18/4]=0;s31_worker_backend=&p;s31_worker_owner=&w;
    reads=writes=checks=bad_check=bad_read=now_calls=expire_at=delay_calls=0;now=now_us=0;
}
static long call(unsigned int cmd,u32 *value);
"""
dt_mock=r"""
#define SYSTEM_SCHEDULING 2
#define IS_ENABLED(config) (0 || !strcmp(#config,"CONFIG_RISCV_EXPERIMENTAL_F_ONLY") || \
    !strcmp(#config,"CONFIG_SMP") || !strcmp(#config,"CONFIG_MMU") || \
    !strcmp(#config,"CONFIG_PM_SLEEP") || !strcmp(#config,"CONFIG_SYSFS") || \
    !strcmp(#config,"CONFIG_DMA_GLOBAL_POOL"))
struct device_node { const char *flags[85]; };

static bool of_property_present(const struct device_node *np,const char *key)
{
    for(unsigned i=0;np && i<ARRAY_SIZE(np->flags);i++)
        if(np->flags[i] && !strcmp(np->flags[i],key))
            return true;
    return false;
}
static int s31_owner_lock=1,s31_worker_misc;
static bool s31_worker_registered;
static struct s31_prepared_bench *dev_get_drvdata(struct device *dev)
{assert(dev);return &p;}
static int misc_register(int *misc){assert(misc==&s31_worker_misc);return 0;}
"""
test=r"""
static long call(unsigned int cmd,u32 *value){return s31_worker_ioctl(&file,cmd,(unsigned long)value);}
static void start(void){assert(!call(S31_PHY_WORKER_START,NULL));}
static void ready(void){u32 x=99;reset();start();assert(!call(S31_PHY_WORKER_READ_BB,&x)&&x==0);reads=checks=now_calls=0;}
static void test_bias_profiles(void)
{
    struct device_node np={.flags={
        S31_RUNTIME_BIAS_M0_TEST_DT, S31_RUNTIME_ANA_DT, S31_RUNTIME_FE_DT,
        S31_RUNTIME_WORKER_DT, S31_RUNTIME_CLOCK_PAIR_DT, S31_RUNTIME_FE_CLOCK_DT,
        S31_RUNTIME_CLOCK_DT, S31_RUNTIME_PREFIX_DT, S31_RUNTIME_HOLD_DT,
        S31_HANDOFF_INHIBIT_DT, S31_HANDOFF_OBSERVE_DT, S31_RUNTIME_NEGATIVE_DT,
        "esp,modem-pau-snapshot", "esp,modem-icg-select-bench",
        "esp,modem-hp-clkrst", "esp,modem-lp-aon-clkrst",
        "esp,modem-prepared-ana-snapshot", "esp,modem-persistent-prepared-bench",
        "esp,modem-cal-clock-bench", "esp,modem-xtal-snapshot", "esp,modem-sar-snapshot",
        "esp,modem-fe-bench", "esp,modem-bb-bench", "esp,modem-gate-bench",
        "esp,modem-pll-bench", "esp,modem-icg-bench",
    }};
    struct device dev={&np}, claims={0};
    const char *conflicts[]={
        S31_RUNTIME_BIAS_M0_DT, S31_RUNTIME_BBPLL_M0_DT, S31_RUNTIME_BIAS_READ_DT,
        S31_RUNTIME_BIAS_REL_DT, S31_RUNTIME_BIAS_TEST_DT, S31_RUNTIME_BIAS_BIT1_DT,
        S31_RUNTIME_BIAS_CTRL_DT, S31_RUNTIME_BIAS_M0_BIT_DT,
        S31_RUNTIME_BIAS_VENDOR_DT,
    };
    system_state=SYSTEM_SCHEDULING;
    assert(!s31_check_profile(&dev,&claims));
    assert(s31_check_profile(&dev,&dev)==-EINVAL);
    for(unsigned i=1;i<=7;i++){
        const char *saved=np.flags[i];
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    for(unsigned i=0;i<ARRAY_SIZE(conflicts);i++){
        np.flags[26]=conflicts[i];
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
    }
    np.flags[26]=NULL;
    p.runtime_enabled=p.runtime_bbpll_m0=true;
    p.ana_power_expected=0x40000000;
    assert(s31_worker_register(&claims,&np)==-EINVAL);
    p.ana_power_expected=0xc0000000;
    assert(!s31_worker_register(&claims,&np) && s31_worker_registered);
    assert(p.worker_bias_read && p.worker_bias_test && p.worker_bias_m0_test);
    assert(!p.worker_bias_bit1 && !p.worker_bias_ctrl);
    np.flags[0]=S31_RUNTIME_BIAS_M0_BIT_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_bias_read && p.worker_bias_test && p.worker_bias_m0_test && p.worker_bias_bit1 && !p.worker_bias_ctrl);
    np.flags[26]=S31_RUNTIME_BIAS_M0_TEST_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL && s31_worker_register(&claims,&np)==-EINVAL);
    np.flags[26]=NULL;
    np.flags[0]=S31_RUNTIME_BIAS_M0_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_bias_read && !p.worker_bias_test && !p.worker_bias_m0_test);
    np.flags[0]=S31_RUNTIME_BIAS_VENDOR_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_bias_vendor && p.worker_bias_read && !p.worker_bias_test &&
           !p.worker_bias_bit1 && !p.worker_bias_ctrl && !p.worker_bias_m0_test);
    assert(!p.worker_rf_pwr);
    np.flags[0]=S31_RUNTIME_RF_PWR_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rf_pwr && p.worker_bias_vendor && p.worker_bias_read);
    assert(!p.worker_rf_observe);
    np.flags[26]=S31_RUNTIME_RF_OBSERVE_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rf_observe && !p.worker_pbus_read);
    np.flags[27]=S31_RUNTIME_PBUS_READ_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_pbus_read && p.worker_rf_observe && !p.worker_pbus_inverse);
    np.flags[29]=S31_RUNTIME_PBUS_GROUP_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[28]=S31_RUNTIME_PBUS_INVERSE_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_pbus_group && p.worker_pbus_inverse &&
           p.worker_pbus_read && p.worker_rf_observe);
    for (unsigned i=26;i<=28;i++) {
        const char *saved=np.flags[i];
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!p.worker_sw_timing);
    np.flags[30]=S31_RUNTIME_SW_TIMING_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_sw_timing);
    for (unsigned i=26;i<=29;i++) {
        const char *saved=np.flags[i];
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!p.worker_bbpll_reg4 && s31_worker_rf_final_ms(&p)==150);
    np.flags[32]=S31_RUNTIME_POWERED_REG4_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[31]=S31_RUNTIME_BBPLL_REG4_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_bbpll_reg4 && s31_worker_rf_final_ms(&p)==200);
    assert(p.worker_powered_reg4 && s31_worker_rf_window_ms(&p)==250);
    np.flags[33]=S31_RUNTIME_ADC_DIGITAL_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_adc_digital && s31_worker_rf_window_ms(&p)==450);
    assert(!p.worker_pwdet_fe_inventory);
    np.flags[35]=S31_RUNTIME_PWDET_FE_INVENTORY_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[34]=S31_RUNTIME_MASTER_TERMINAL_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_master_trial && p.worker_pwdet_fe_inventory);
    assert(!p.worker_analog_inventory);
    np.flags[37]=S31_RUNTIME_ANALOG_INVENTORY_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[36]=S31_RUNTIME_PWDET_FE_PARTIAL_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_pwdet_fe_partial && s31_worker_rf_window_ms(&p)==850);
    assert(p.worker_analog_inventory);
    assert(!p.worker_tsens_dac);
    np.flags[38]=S31_RUNTIME_TSENS_DAC_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_tsens_dac && s31_worker_rf_window_ms(&p)==1250);
    np.flags[39]=S31_RUNTIME_TSENS_MEASURE_DT;
    assert(!s31_check_profile(&dev,&claims));
    b.tsens=&measure_ctrl;
    assert(s31_worker_rf_window_ms(&p)==1920);
    np.flags[40]=S31_RUNTIME_RC_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rc && s31_worker_rf_window_ms(&p)==3420);
    np.flags[41]=S31_RUNTIME_FILTER_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_filter && s31_worker_rf_window_ms(&p)==7920);
    np.flags[42]=S31_RUNTIME_RFPLL_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rfpll && s31_worker_rf_window_ms(&p)==12920);
    assert(!p.worker_rfpll_freq);
    assert(!p.worker_rfpll_cap);
    np.flags[44]=S31_RUNTIME_RFPLL_CAP_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[43]=S31_RUNTIME_RFPLL_FREQ_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rfpll_freq && p.worker_rfpll_cap && s31_worker_rf_window_ms(&p)==20920);
    np.flags[45]=S31_RUNTIME_POST_CAP_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_post_cap && s31_worker_rf_window_ms(&p)==22920);
    assert(!p.worker_sar2_xtal && !p.worker_rx_bootstrap);
    np.flags[47]=S31_RUNTIME_RX_BOOTSTRAP_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[46]=S31_RUNTIME_SAR2_XTAL_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_sar2_xtal && p.worker_rx_bootstrap && s31_worker_rf_window_ms(&p)==27320);
    np.flags[48]=S31_RUNTIME_RX_ACTIVE_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rx_active && s31_worker_rf_window_ms(&p)==27570);
    np.flags[49]=S31_RUNTIME_RX_ANALOG_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rx_analog && !p.worker_rx_noise && s31_worker_rf_window_ms(&p)==29070);
    np.flags[51]=S31_RUNTIME_RX_DMA_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rx_analog && !p.worker_rx_noise && p.worker_rx_dma && !p.worker_mac_rx);
    assert(s31_worker_rf_window_ms(&p)==29070);
    np.flags[52]=S31_RUNTIME_MAC_RX_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_rx && s31_worker_rf_window_ms(&p)==31070);
    assert(!p.worker_mac_policy && !p.worker_mac_tx);
    np.flags[54]=S31_RUNTIME_MAC_TX_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[53]=S31_RUNTIME_MAC_POLICY_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_policy && p.worker_mac_tx && s31_worker_rf_window_ms(&p)==33070);
    np.flags[55]=S31_RUNTIME_MAC_RESPONSE_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_response && s31_worker_rf_window_ms(&p)==34070);
    np.flags[56]=S31_RUNTIME_MAC_CLOCK_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_clock && s31_worker_rf_window_ms(&p)==41070);
    assert(!p.worker_mac_rx_survey);
    np.flags[58]=S31_RUNTIME_MAC_ON_BASE_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL && !p.worker_mac_on_base);
    np.flags[57]=S31_RUNTIME_MAC_RX_SURVEY_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_rx_survey && p.worker_mac_on_base && s31_worker_rf_window_ms(&p)==41070);
    assert(!p.worker_mac_on_rx_analog && s31_worker_mac_clock_dwell_ms(&p)==43150);
    np.flags[59]=S31_RUNTIME_MAC_ON_RX_ANALOG_DT;
    np.flags[58]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[58]=S31_RUNTIME_MAC_ON_BASE_DT;
    np.flags[49]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[49]=S31_RUNTIME_RX_ANALOG_DT;
    np.flags[50]=S31_RUNTIME_RX_NOISE_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[50]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_analog && s31_worker_mac_clock_dwell_ms(&p)==47150);
    assert(s31_worker_rf_window_ms(&p)==45070);
    assert(!p.worker_rfpll_ch7);
    np.flags[60]=S31_RUNTIME_RFPLL_CH7_DT;
    np.flags[59]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[59]=S31_RUNTIME_MAC_ON_RX_ANALOG_DT;
    np.flags[43]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[43]=S31_RUNTIME_RFPLL_FREQ_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rfpll_ch7 && s31_worker_mac_clock_dwell_ms(&p)==47150);
    assert(!p.worker_mac_on_rx_state);
    np.flags[61]=S31_RUNTIME_MAC_ON_RX_STATE_DT;
    np.flags[60]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[60]=S31_RUNTIME_RFPLL_CH7_DT;
    np.flags[59]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[59]=S31_RUNTIME_MAC_ON_RX_ANALOG_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_state && s31_worker_mac_clock_dwell_ms(&p)==47150);
    assert(!p.worker_mac_on_rx_reload);
    np.flags[62]=S31_RUNTIME_MAC_ON_RX_RELOAD_DT;
    np.flags[61]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[61]=S31_RUNTIME_MAC_ON_RX_STATE_DT;
    np.flags[60]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[60]=S31_RUNTIME_RFPLL_CH7_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_reload && s31_worker_mac_clock_dwell_ms(&p)==49150);
    assert(!p.worker_mac_on_rx_format);
    np.flags[63]=S31_RUNTIME_MAC_ON_RX_FORMAT_DT;
    np.flags[62]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[62]=S31_RUNTIME_MAC_ON_RX_RELOAD_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_format && s31_worker_mac_clock_dwell_ms(&p)==49150);
    assert(!p.worker_mac_on_rx_enable);
    np.flags[64]=S31_RUNTIME_MAC_ON_RX_ENABLE_DT;
    np.flags[63]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[63]=S31_RUNTIME_MAC_ON_RX_FORMAT_DT;
    np.flags[62]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[62]=S31_RUNTIME_MAC_ON_RX_RELOAD_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_enable && s31_worker_mac_clock_dwell_ms(&p)==51150);
    assert(s31_worker_mac_clock_ms(&p)==S31_MAC_CLOCK_MS+S31_MAC_ON_RX_ANALOG_MS+4000);
    assert(!p.worker_mac_on_tx_isolation);
    np.flags[65]=S31_RUNTIME_MAC_ON_TX_ISOLATION_DT;
    np.flags[64]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[64]=S31_RUNTIME_MAC_ON_RX_ENABLE_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_tx_isolation && s31_worker_mac_clock_dwell_ms(&p)==52150);
    assert(s31_worker_mac_clock_ms(&p)==S31_MAC_CLOCK_MS+S31_MAC_ON_RX_ANALOG_MS+5000);
    assert(!p.worker_mac_on_rx_window);
    np.flags[66]=S31_RUNTIME_MAC_ON_RX_WINDOW_DT;
    for (unsigned i=0;i<66;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_window && s31_worker_mac_clock_dwell_ms(&p)==56150);
    assert(s31_worker_mac_clock_ms(&p)==S31_MAC_CLOCK_MS+S31_MAC_ON_RX_ANALOG_MS+9000);
    assert(!p.worker_mac_on_rx_release);
    np.flags[67]=S31_RUNTIME_MAC_ON_RX_RELEASE_DT;
    np.flags[66]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[66]=S31_RUNTIME_MAC_ON_RX_WINDOW_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_release && s31_worker_mac_clock_dwell_ms(&p)==56150);
    assert(!p.worker_mac_on_rx_sniffer);
    np.flags[68]=S31_RUNTIME_MAC_ON_RX_SNIFFER_DT;
    for (unsigned i=0;i<68;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_sniffer && s31_worker_mac_clock_dwell_ms(&p)==56150);
    assert(!p.worker_mac_on_rx_phy_snapshot);
    np.flags[69]=S31_RUNTIME_MAC_ON_RX_PHY_SNAPSHOT_DT;
    for (unsigned i=0;i<69;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_phy_snapshot && s31_worker_mac_clock_dwell_ms(&p)==56150);
    assert(!p.worker_mac_on_rx_coex && !p.worker_mac_on_rx_lp_route);
    np.flags[70]=S31_RUNTIME_MAC_ON_RX_LP_ROUTE_DT;
    for (unsigned i=0;i<70;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_lp_route && s31_worker_mac_clock_dwell_ms(&p)==56150);
    assert(!p.worker_mac_on_rx_lp_root);
    np.flags[71]=S31_RUNTIME_MAC_ON_RX_LP_ROOT_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_lp_root && s31_worker_mac_clock_dwell_ms(&p)==56150);
    assert(!p.worker_mac_on_rx_d71);
    np.flags[73]=S31_RUNTIME_MAC_ON_RX_D71_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[72]=S31_RUNTIME_MAC_ON_RX_TIMG_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_d71 && !p.worker_mac_on_rx_coex && !p.worker_mac_on_rx_d72);
    assert(!claims.of_node && !p.worker_d70b2_xtal_diag);
    assert(s31_worker_mac_clock_dwell_ms(&p)==56150);
    np.flags[75]=S31_RUNTIME_MAC_ON_RX_D72_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_d72 && s31_worker_mac_clock_dwell_ms(&p)==56150);
    for (unsigned i=72;i<=73;i++) {
        const char *saved=np.flags[i];
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    np.flags[74]=S31_RUNTIME_MAC_ON_RX_COEX_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[74]=NULL;
    assert(!p.worker_mac_on_rx_d73 && !p.mac_rx_d73_coex_on);
    np.flags[77]=S31_RUNTIME_MAC_ON_RX_D73_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!claims.of_node && p.worker_mac_on_rx_d73 && !p.mac_rx_d73_coex_on);
    assert(s31_worker_mac_clock_dwell_ms(&p)==56150);
    for (unsigned i=72;i<=75;i++) {
        const char *saved=np.flags[i];
        np.flags[i]=i==74 ? S31_RUNTIME_MAC_ON_RX_COEX_DT : NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!p.worker_mac_on_rx_d74);
    np.flags[78]=S31_RUNTIME_MAC_ON_RX_D74_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!claims.of_node && p.worker_mac_on_rx_d74);
    assert(s31_worker_mac_clock_dwell_ms(&p)==56150);
    for (unsigned i=70;i<=77;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!p.worker_mac_on_rx_d75);
    np.flags[80]=S31_RUNTIME_MAC_ON_RX_D78_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[80]=NULL;
    np.flags[79]=S31_RUNTIME_MAC_ON_RX_D75_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!claims.of_node && p.worker_mac_on_rx_d75 && p.worker_mac_on_rx_d74);
    assert(!p.worker_mac_on_rx_d78);
    np.flags[80]=S31_RUNTIME_MAC_ON_RX_D78_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_d78 && p.rx_dma_capacity==S31_RX_DMA_BUF_SIZE);
    np.flags[81]=S31_RUNTIME_RX_DMA_CAPACITY_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.rx_dma_capacity==S31_RX_DMA_CAPACITY_1700);
    for (unsigned i=0;i<81;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    np.flags[82]=S31_RUNTIME_MAC_RX_FORMAT_D92_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_rx_format_d92 && !p.worker_mac_rx_beacon_reload_d93);
    np.flags[83]=S31_RUNTIME_MAC_RX_BEACON_RELOAD_D93_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[82]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_rx_beacon_reload_d93 && !p.worker_mac_rx_format_d92);
    for (unsigned i=0;i<82;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    np.flags[83]=NULL;
    puts("D93_PROFILE_MODEL_PASS");
    np.flags[84]=S31_RUNTIME_MAC_RX_COMBINED_D94_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_rx_format_d92 && p.worker_mac_rx_beacon_reload_d93);
    for (unsigned i=0;i<82;i++) {
        const char *saved=np.flags[i];
        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    np.flags[82]=S31_RUNTIME_MAC_RX_FORMAT_D92_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[82]=NULL;
    np.flags[83]=S31_RUNTIME_MAC_RX_BEACON_RELOAD_D93_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[83]=NULL;
    np.flags[84]=NULL;
    puts("D94_COMBINED_PROFILE_MODEL_PASS");
    np.flags[82]=S31_RUNTIME_MAC_RX_FORMAT_D92_DT;
    np.flags[81]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[82]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!p.worker_mac_rx_format_d92 && !p.worker_mac_rx_beacon_reload_d93);
    assert(p.rx_dma_capacity==S31_RX_DMA_BUF_SIZE);
    puts("D90C_PROFILE_MODEL_PASS");
    puts("D92_PROFILE_MODEL_PASS");
    np.flags[80]=NULL;
    for (unsigned i=0;i<79;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    np.flags[74]=S31_RUNTIME_MAC_ON_RX_COEX_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[74]=np.flags[79]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!p.worker_mac_on_rx_d75 && p.worker_mac_on_rx_d74);
    puts("D75_PROFILE_PASS");
    np.flags[78]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!p.worker_mac_on_rx_d74 && p.worker_mac_on_rx_d73);
    puts("D74_PROFILE_PASS");
    np.flags[77]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!p.worker_mac_on_rx_d73 && p.worker_mac_on_rx_d72);
    puts("D73_PROFILE_PASS");
    np.flags[76]=S31_RUNTIME_D70B2_XTAL_DIAG_DT;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!claims.of_node && p.worker_d70b2_xtal_diag);
    np.flags[75]=np.flags[76]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!p.worker_mac_on_rx_d72 && !p.worker_d70b2_xtal_diag);
    puts("D72_PROFILE_AND_SAR2_REGISTRATION_PASS");
    np.flags[74]=np.flags[73]=np.flags[72]=NULL;
    np.flags[70]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[70]=S31_RUNTIME_MAC_ON_RX_COEX_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[70]=S31_RUNTIME_MAC_ON_RX_LP_ROUTE_DT;
    np.flags[71]=S31_RUNTIME_MAC_ON_RX_COEX_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[71]=NULL;
    np.flags[70]=S31_RUNTIME_MAC_ON_RX_COEX_DT;
    for (unsigned i=0;i<70;i++) {
        const char *saved=np.flags[i];

        if (!saved)
            continue;
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_on_rx_coex && s31_worker_mac_clock_dwell_ms(&p)==56150);
    np.flags[70]=NULL;
    np.flags[69]=NULL;
    np.flags[68]=NULL;
    np.flags[67]=NULL;
    np.flags[66]=NULL;
    np.flags[65]=NULL;
    np.flags[64]=NULL;
    np.flags[63]=NULL;
    np.flags[62]=NULL;
    np.flags[61]=NULL;
    np.flags[60]=NULL;
    np.flags[59]=NULL;
    np.flags[58]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(!p.worker_mac_on_base);
    np.flags[56]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[56]=S31_RUNTIME_MAC_CLOCK_DT;
    np.flags[57]=NULL;
    np.flags[55]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[55]=S31_RUNTIME_MAC_RESPONSE_DT;
    np.flags[56]=NULL;
    np.flags[54]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[55]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_mac_policy && !p.worker_mac_tx && !p.worker_mac_response &&
           s31_worker_rf_window_ms(&p)==32070);
    np.flags[52]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[52]=S31_RUNTIME_MAC_RX_DT;
    np.flags[53]=NULL;
    np.flags[51]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[51]=S31_RUNTIME_RX_DMA_DT;
    np.flags[50]=S31_RUNTIME_RX_NOISE_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[50]=np.flags[52]=NULL;
    np.flags[49]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[49]=S31_RUNTIME_RX_ANALOG_DT;
    np.flags[50]=S31_RUNTIME_RX_NOISE_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[51]=NULL;
    assert(!s31_check_profile(&dev,&claims) && !s31_worker_register(&claims,&np));
    assert(p.worker_rx_analog && p.worker_rx_noise && !p.worker_rx_dma && s31_worker_rf_window_ms(&p)==29070);
    np.flags[49]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[50]=NULL;
    np.flags[49]=S31_RUNTIME_RX_ANALOG_DT;
    np.flags[48]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[49]=NULL;
    np.flags[48]=S31_RUNTIME_RX_ACTIVE_DT;
    np.flags[47]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[48]=NULL;
    assert(!s31_worker_register(&claims,&np));
    assert(!p.worker_rx_bootstrap && s31_worker_rf_window_ms(&p)==23320);
    np.flags[45]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[45]=S31_RUNTIME_POST_CAP_DT;
    np.flags[46]=NULL;
    np.flags[44]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[45]=NULL;
    np.flags[42]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[42]=S31_RUNTIME_RFPLL_DT;
    np.flags[43]=NULL;
    np.flags[41]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[41]=S31_RUNTIME_FILTER_DT;
    np.flags[42]=NULL;
    assert(!s31_worker_register(&claims,&np) && !p.worker_rfpll);
    np.flags[40]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[40]=S31_RUNTIME_RC_DT;
    np.flags[41]=NULL;
    assert(!s31_worker_register(&claims,&np) && !p.worker_filter);
    np.flags[39]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[39]=S31_RUNTIME_TSENS_MEASURE_DT;
    np.flags[40]=NULL;
    b.tsens=NULL;
    np.flags[38]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[39]=NULL;
    np.flags[38]=S31_RUNTIME_TSENS_DAC_DT;
    np.flags[37]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[38]=NULL;
    np.flags[35]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[36]=NULL;
    assert(!s31_worker_register(&claims,&np) && !p.worker_pwdet_fe_inventory);
    assert(s31_check_profile(&dev,&dev)==-EINVAL);
    np.flags[33]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[33]=S31_RUNTIME_ADC_DIGITAL_DT;
    np.flags[34]=NULL;
    assert(!s31_worker_register(&claims,&np) && !p.worker_master_trial);
    np.flags[32]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[33]=NULL;
    assert(!s31_worker_register(&claims,&np) && !p.worker_powered_reg4 && !p.worker_adc_digital);
    np.flags[30]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[31]=NULL;
    np.flags[29]=NULL;
    assert(!s31_worker_register(&claims,&np) && !p.worker_pbus_group);
    np.flags[27]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[27]=S31_RUNTIME_PBUS_READ_DT;
    np.flags[28]=NULL;
    np.flags[26]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[26]=S31_RUNTIME_RF_OBSERVE_DT;
    np.flags[27]=NULL;
    np.flags[0]=S31_RUNTIME_BIAS_VENDOR_DT;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[0]=S31_RUNTIME_RF_PWR_DT;
    np.flags[2]=NULL;
    assert(s31_check_profile(&dev,&claims)==-EINVAL);
    np.flags[2]=S31_RUNTIME_FE_DT;
    for (unsigned i=0;i<ARRAY_SIZE(conflicts);i++) {
        np.flags[26]=conflicts[i];
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
    }
    np.flags[26]=NULL;
    for(unsigned i=1;i<=7;i++){
        const char *saved=np.flags[i];
        np.flags[i]=NULL;
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        np.flags[i]=saved;
    }
    for(unsigned i=0;i<=ARRAY_SIZE(conflicts);i++){
        np.flags[26]=i==ARRAY_SIZE(conflicts)?S31_RUNTIME_BIAS_M0_TEST_DT:conflicts[i];
        assert(s31_check_profile(&dev,&claims)==-EINVAL);
        if(strcmp(np.flags[26],S31_RUNTIME_BBPLL_M0_DT))
            assert(s31_worker_register(&claims,&np)==-EINVAL);
    }
    np.flags[26]=NULL;
    assert(s31_check_profile(&dev,&dev)==-EINVAL);
    p.runtime_bbpll_m0=false;
    assert(s31_worker_register(&claims,&np)==-EINVAL);
    p.runtime_bbpll_m0=true;p.ana_power_expected=0x40000000;
    assert(s31_worker_register(&claims,&np)==-EINVAL);
    system_state=SYSTEM_RUNNING;
    puts("S31_WORKER_BIAS_M0_PROFILE_MODEL_PASS 8 conflicts, 7 missing prerequisites, dedicated owner, released PMU, and read-only profile");
}
static void test_rc_params(void)
{
    static const int numerator[]={82,82,820,820,820,820};
    static const int denominator[]={200,400,3744,4160,2288,3328};
    static const int lo[]={2,2,0,0,0,0}, hi[]={40,20,30,20,30,20};

    for (unsigned code=0;code<64;code++) {
        int scaled=56+(code<=45 ? code : 50), params[6];

        s31_worker_rc_params(code,params);
        for (unsigned i=0;i<6;i++) {
            int quotient=0, product=scaled*numerator[i];

            while (product>=denominator[i]) {
                product-=denominator[i];
                quotient++;
            }
            assert(params[i]==min(hi[i],max(lo[i],quotient-8)));
        }
    }
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--profile-only")) {
        test_bias_profiles();
        return 0;
    }
    test_rc_params();
    u32 x=0,bad=2;
    test_bias_profiles();
    ready();assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));assert(writes==1 && w.bb_written && p.worker_bb_checked);
    assert(!call(S31_PHY_WORKER_READ_FE,&x)&&x==0x00800050);
    assert(call(S31_PHY_WORKER_CLEAR_BB,&bad)==-EALREADY);
    assert(call(S31_PHY_WORKER_READ_FE,&x)==-EALREADY && writes==1);
    reset();assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ESTALE&&!writes);
    reset();start();x=0;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EINVAL&&!writes);
    ready();assert(call(S31_PHY_WORKER_CLEAR_BB,&bad)==-EINVAL&&!writes);
    ready();w.bb_value=2;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EINVAL&&!writes);
    ready();p.worker_write=false;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ENOTTY&&!writes);
    ready();current=&foreign;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EPERM&&!writes);
    ready();privileged=false;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EPERM&&!writes);
    ready();assert(call(S31_PHY_WORKER_CLEAR_BB,NULL)==-EFAULT&&!writes);
    ready();now=1000;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ESTALE&&!writes);
    ready();expire_at=2;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ESTALE&&!writes);
    ready();w.generation=2;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ESTALE&&!writes);
    ready();s31_worker_backend=NULL;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-ENODEV&&!writes);
    for(unsigned i=1;i<=3;i++){
        ready();bad_check=i;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EIO && s31_icg_bench_fault);
        assert(writes==(i==3));assert(p.worker_bb_checked==(i==3));
    }
    for(unsigned i=1;i<=4;i++){
        ready();bad_read=i;assert(call(S31_PHY_WORKER_CLEAR_BB,&x)==-EIO && s31_icg_bench_fault);
        assert(writes==(i>=3));assert(p.worker_bb_checked==(i>=3));
    }
    ready();assert(call(S31_PHY_WORKER_READ_FE,&x)==-EINVAL&&!writes);
    ready();assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));fe[0x890/4]^=1;
    assert(call(S31_PHY_WORKER_READ_FE,&x)==-EIO&&s31_icg_bench_fault&&writes==1);
    puts("S31_WORKER_BB_CLEAR_MODEL_PASS 21 negative conditions; fixed zero BB store");
    const u32 stages[]={0x00800850,0x00800a50};
    for(unsigned n=1;n<=2;n++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned i=0;i<n;i++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));
            x=stages[i];assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        assert(p.worker_fe_stage==n && delay_calls==n);
        now=1000;s31_worker_owner=NULL;
        assert(!s31_worker_fe_restore(&p));
        assert(!p.worker_fe_stage && fe[0x890/4]==0x00800050 && delay_calls==n+2);
    }
    ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
    x=stages[0];assert(call(S31_PHY_WORKER_FORCE_FE,&x)==-EINVAL && writes==1);
    assert(!call(S31_PHY_WORKER_READ_FE,&x));
    x=stages[1];assert(call(S31_PHY_WORKER_FORCE_FE,&x)==-EINVAL && writes==1);
    x=stages[0];p.worker_fe_off=false;
    assert(call(S31_PHY_WORKER_FORCE_FE,&x)==-ENOTTY && writes==1);
    p.worker_fe_off=true;now=1000;
    assert(call(S31_PHY_WORKER_FORCE_FE,&x)==-ESTALE && writes==1);
    for(unsigned i=1;i<=5;i++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));assert(!call(S31_PHY_WORKER_READ_FE,&x));
        x=stages[0];checks=0;bad_check=i;
        assert(call(S31_PHY_WORKER_FORCE_FE,&x)==-EIO && s31_icg_bench_fault);
        assert(writes==1+(i>=3));
        assert(p.worker_fe_stage==(i>=3));
    }
    ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));assert(!call(S31_PHY_WORKER_READ_FE,&x));
    x=stages[0];assert(!call(S31_PHY_WORKER_FORCE_FE,&x));fe[0x890/4]^=1;
    assert(s31_worker_fe_restore(&p)==-EIO && p.worker_fe_stage==1 && writes==2);
    puts("S31_WORKER_FE_MODEL_PASS partial/full restore; 10 negative conditions");
    for(unsigned n=1;n<=3;n++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned i=0;i<2;i++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[i];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        if(n==1)assert(!s31_worker_freq_step(&p,1,false));
        else assert(!call(S31_PHY_WORKER_FREQ_RESET,NULL));
        if(n==3){
            assert(!call(S31_PHY_WORKER_FREQ_DISABLE,NULL));
            assert(!call(S31_PHY_WORKER_ANA_IDLE,NULL));
            assert(call(S31_PHY_WORKER_ANA_IDLE,NULL)==-EINVAL);
        }
        assert(p.worker_freq_stage==n);
        now=1000;s31_worker_owner=NULL;
        assert(!s31_worker_freq_restore(&p));
        assert(!p.worker_freq_stage && fe[0x1c/4]==0);
        assert(!s31_worker_fe_restore(&p));
        assert(!p.worker_fe_stage && fe[0x890/4]==0x00800050);
    }
    ready();assert(call(S31_PHY_WORKER_FREQ_RESET,NULL)==-EINVAL);
    x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
    for(unsigned i=0;i<2;i++){
        assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[i];
        assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
    }
    assert(call(S31_PHY_WORKER_FREQ_DISABLE,NULL)==-EINVAL);
    assert(call(S31_PHY_WORKER_ANA_IDLE,NULL)==-EINVAL);
    p.worker_freq=false;assert(call(S31_PHY_WORKER_FREQ_RESET,NULL)==-ENOTTY);
    p.worker_freq=true;
    ana_drift=true;assert(call(S31_PHY_WORKER_FREQ_RESET,NULL)==-EIO && s31_icg_bench_fault && !p.worker_freq_stage);
    for(unsigned i=1;i<=16;i++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned j=0;j<2;j++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        checks=0;bad_check=i;
        assert(call(S31_PHY_WORKER_FREQ_RESET,NULL)==-EIO && s31_icg_bench_fault);
        assert(writes==3u+(i>4)+(i>12));
        assert(p.worker_freq_stage==(i>12?2:i>4?1:0));
    }
    for(unsigned i=1;i<=16;i++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned j=0;j<2;j++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        assert(!call(S31_PHY_WORKER_FREQ_RESET,NULL));
        assert(!call(S31_PHY_WORKER_FREQ_DISABLE,NULL));
        now=1000;checks=0;bad_check=i;
        assert(s31_worker_freq_restore(&p)==-EIO);
        assert(writes==6u+(i>4)+(i>12));
        assert(p.worker_freq_stage==(i>4?4:3));
        assert(p.worker_fe_stage==2);
    }
    ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
    for(unsigned j=0;j<2;j++){
        assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
        assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
    }
    now_calls=0;expire_at=3;
    assert(call(S31_PHY_WORKER_FREQ_RESET,NULL)==-ESTALE);
    assert(p.worker_freq_stage==1 && writes==4 && !s31_icg_bench_fault);
    assert(!s31_worker_freq_restore(&p) && !s31_worker_fe_restore(&p));
    puts("S31_WORKER_FREQ_MODEL_PASS 3 restoration prefixes, 32 grant losses, partial expiry and negative order/analog drift");
    for(unsigned n=0;n<6;n++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned j=0;j<2;j++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        assert(!call(S31_PHY_WORKER_FREQ_RESET,NULL));
        assert(!call(S31_PHY_WORKER_FREQ_DISABLE,NULL));
        assert(call(S31_PHY_WORKER_READ_XTAL,&x)==-EINVAL);
        assert(!call(S31_PHY_WORKER_ANA_IDLE,NULL));
        x=39;
        assert(call(S31_PHY_WORKER_SET_XTAL,&x)==-EINVAL && writes==6);
        if(n==1){p.worker_xtal=false;assert(call(S31_PHY_WORKER_READ_XTAL,&x)==-ENOTTY);continue;}
        if(n==2){p.xtal=26;assert(call(S31_PHY_WORKER_READ_XTAL,&x)==-EIO && s31_icg_bench_fault);continue;}
        if(n==3){lp[0x28/4]=38;assert(call(S31_PHY_WORKER_READ_XTAL,&x)==-EIO && s31_icg_bench_fault);continue;}
        assert(!call(S31_PHY_WORKER_READ_XTAL,&x)&&x==39);
        assert(call(S31_PHY_WORKER_READ_XTAL,&x)==-EALREADY);
        x=38;assert(call(S31_PHY_WORKER_SET_XTAL,&x)==-EINVAL && writes==6);
        x=39;
        if(n==4){now=1000;assert(call(S31_PHY_WORKER_SET_XTAL,&x)==-ESTALE && writes==6);continue;}
        if(n==5){bad_check=checks+6;assert(call(S31_PHY_WORKER_SET_XTAL,&x)==-EIO && s31_icg_bench_fault && writes==7 && p.worker_xtal_checked);continue;}
        assert(!call(S31_PHY_WORKER_SET_XTAL,&x)&&writes==7&&p.worker_xtal_checked);
        assert(call(S31_PHY_WORKER_SET_XTAL,&x)==-EALREADY);
        assert(!s31_worker_xtal_check(&p,NULL));
        lp[0x28/4]=38;assert(s31_worker_xtal_check(&p,NULL)==-EIO);
    }
    puts("S31_WORKER_XTAL_MODEL_PASS exact 40MHz tick; order/value/expiry/drift/grant refusals");
    for(unsigned n=0;n<6;n++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned j=0;j<2;j++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        assert(!call(S31_PHY_WORKER_FREQ_RESET,NULL));
        assert(!call(S31_PHY_WORKER_FREQ_DISABLE,NULL));
        assert(!call(S31_PHY_WORKER_ANA_IDLE,NULL));
        assert(!call(S31_PHY_WORKER_READ_XTAL,&x)&&x==39);
        assert(call(S31_PHY_WORKER_READ_RF,&x)==-EINVAL);
        assert(!call(S31_PHY_WORKER_SET_XTAL,&x));
        x=0x104;
        assert(call(S31_PHY_WORKER_SET_RF,&x)==-EINVAL && writes==7);
        if(n==1){p.worker_rf=false;assert(call(S31_PHY_WORKER_READ_RF,&x)==-ENOTTY);continue;}
        if(n==2){fe[0x800/4]=0x104;assert(call(S31_PHY_WORKER_READ_RF,&x)==-EIO && s31_icg_bench_fault);continue;}
        assert(!call(S31_PHY_WORKER_READ_RF,&x)&&x==0x100);
        assert(call(S31_PHY_WORKER_READ_RF,&x)==-EALREADY);
        assert(call(S31_PHY_WORKER_SET_RF,&x)==-EINVAL);
        x=0x104;
        if(n==3){now=1000;assert(call(S31_PHY_WORKER_SET_RF,&x)==-ESTALE && writes==7);continue;}
        if(n==4){fe[0x800/4]=0x200;assert(call(S31_PHY_WORKER_SET_RF,&x)==-EIO && s31_icg_bench_fault && writes==7);continue;}
        assert(!call(S31_PHY_WORKER_SET_RF,&x)&&writes==8&&p.worker_rf_attempted);
        assert(call(S31_PHY_WORKER_SET_RF,&x)==-EALREADY);
        now=1000;
        if(n==5){fe[0x800/4]=0x100;assert(s31_worker_rf_restore(&p)==-EIO && p.worker_rf_attempted && writes==8);continue;}
        assert(!s31_worker_rf_restore(&p)&&!p.worker_rf_attempted&&writes==9&&fe[0x800/4]==0x100);
    }
    puts("S31_WORKER_RF_PREFIX_MODEL_PASS order/value/expiry/drift and independent restoration");
    for(unsigned n=0;n<6;n++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned j=0;j<2;j++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        assert(!call(S31_PHY_WORKER_FREQ_RESET,NULL));
        assert(!call(S31_PHY_WORKER_FREQ_DISABLE,NULL));
        assert(!call(S31_PHY_WORKER_ANA_IDLE,NULL));
        assert(!call(S31_PHY_WORKER_READ_XTAL,&x));
        assert(!call(S31_PHY_WORKER_SET_XTAL,&x));
        assert(call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL)==-EINVAL);
        assert(!call(S31_PHY_WORKER_READ_RF,&x));x|=4;
        assert(!call(S31_PHY_WORKER_SET_RF,&x));
        if(n==1){p.worker_clock=false;assert(call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL)==-ENOTTY && writes==8);continue;}
        if(n==2){now=1000;assert(call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL)==-ESTALE && writes==8);continue;}
        if(n==3){ana[0x18/4]=U32_MAX;assert(call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL)==-EIO && s31_icg_bench_fault && writes==8);continue;}
        if(n==4){bad_check=checks+1;assert(call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL)==-EIO && s31_icg_bench_fault && writes==8);continue;}
        assert(!call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL)&&writes==8&&p.worker_clock_seen);
        assert(call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL)==-EALREADY);
        u32 snapshot[5];
        assert(!s31_worker_clock_sample(&p,snapshot,NULL)&&!memcmp(snapshot,p.worker_clock_saved,sizeof(snapshot)));
        if(n==5){pmu[0x1c/4]^=1;assert(!s31_worker_clock_sample(&p,snapshot,NULL)&&memcmp(snapshot,p.worker_clock_saved,sizeof(snapshot)));}
    }
    puts("S31_WORKER_CLOCK_MODEL_PASS fixed read-only snapshot, duplicate/order/expiry/drift/grant refusals");
    for(unsigned n=0;n<8;n++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned j=0;j<2;j++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        assert(!call(S31_PHY_WORKER_FREQ_RESET,NULL));
        assert(!call(S31_PHY_WORKER_FREQ_DISABLE,NULL));
        assert(!call(S31_PHY_WORKER_ANA_IDLE,NULL));
        assert(!call(S31_PHY_WORKER_READ_XTAL,&x));
        assert(!call(S31_PHY_WORKER_SET_XTAL,&x));
        fe[0x800/4]=1;
        fe[0x400/4]=0x187;sys[0x14/4]=BIT(10);pmu[0x1c/4]=0x5dc00000;ana[0x18/4]=0x2100e408;
        assert(!call(S31_PHY_WORKER_READ_RF,&x));x|=4;
        assert(!call(S31_PHY_WORKER_SET_RF,&x));
        assert(call(S31_PHY_WORKER_FE_CLOCK,NULL)==-EINVAL);
        assert(!call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL));
        if(n==1){p.worker_fe_clock=false;assert(call(S31_PHY_WORKER_FE_CLOCK,NULL)==-ENOTTY && writes==8);continue;}
        if(n==2){now=1000;assert(call(S31_PHY_WORKER_FE_CLOCK,NULL)==-ESTALE && writes==8);continue;}
        if(n==3){bb80=U32_MAX;assert(call(S31_PHY_WORKER_FE_CLOCK,NULL)==-EOPNOTSUPP && writes==8&&!p.worker_fe_clock_attempted);continue;}
        if(n==4){pmu[0x1c/4]^=1;assert(call(S31_PHY_WORKER_FE_CLOCK,NULL)==-EIO && s31_icg_bench_fault && writes==8);continue;}
        if(n==7){sys[0x14/4]=0;assert(call(S31_PHY_WORKER_FE_CLOCK,NULL)==-EIO && s31_icg_bench_fault && writes==8);continue;}
        assert(!call(S31_PHY_WORKER_FE_CLOCK,NULL)&&writes==9&&p.worker_fe_clock_attempted&&fe[0x800/4]==7);
        assert(call(S31_PHY_WORKER_FE_CLOCK,NULL)==-EALREADY);
        now=1000;
        if(n==5){bb80^=1;assert(s31_worker_fe_clock_restore(&p)==-EIO&&p.worker_fe_clock_attempted&&writes==9);continue;}
        if(n==6){bad_check=checks+1;assert(s31_worker_fe_clock_restore(&p)==-EIO&&p.worker_fe_clock_attempted&&writes==9);continue;}
        assert(!s31_worker_fe_clock_restore(&p)&&!p.worker_fe_clock_attempted&&writes==10&&fe[0x800/4]==5);
        assert(!s31_worker_rf_restore(&p)&&writes==11&&fe[0x800/4]==1);
    }
    puts("S31_WORKER_FE_CLOCK_MODEL_PASS isolated bit1; ambiguous BB, drift, order, expiry and recovery refusals");
    for(unsigned n=0;n<11;n++){
        ready();x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned j=0;j<2;j++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        assert(!call(S31_PHY_WORKER_FREQ_RESET,NULL));
        assert(!call(S31_PHY_WORKER_FREQ_DISABLE,NULL));
        assert(!call(S31_PHY_WORKER_ANA_IDLE,NULL));
        assert(!call(S31_PHY_WORKER_READ_XTAL,&x));
        assert(!call(S31_PHY_WORKER_SET_XTAL,&x));
        fe[0x800/4]=1;fe[0x400/4]=0x187;sys[0x14/4]=BIT(10);
        pmu[0x1c/4]=0x5dc00000;ana[0x18/4]=0x2100e408;bb80=n==4?1:0;bb_write_mask=0x3fffffff;
        assert(!call(S31_PHY_WORKER_READ_RF,&x));x|=4;
        assert(!call(S31_PHY_WORKER_SET_RF,&x));
        assert(!call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL));
        assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-EINVAL);
        assert(!call(S31_PHY_WORKER_FE_CLOCK,NULL)&&writes==9);
        if(n==1){p.worker_clock_pair=false;assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-ENOTTY && writes==9);continue;}
        if(n==2){now=1000;assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-ESTALE && writes==9);continue;}
        if(n==4){assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-EIO && s31_icg_bench_fault && writes==9);continue;}
        if(n==3){now_calls=0;expire_at=3;assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-ESTALE && writes==10&&p.worker_data_attempted&&!p.worker_bb80_attempted);
            assert(!s31_worker_clock_pair_restore(&p)&&writes==11);continue;}
        if(n==7){bb_write_mask=0;assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-EIO&&s31_icg_bench_fault&&writes==11&&p.worker_bb80_attempted&&p.worker_data_attempted&&!bb80);continue;}
        if(n==8){bb_write_mask=0x00ffffff;assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-EIO&&s31_icg_bench_fault&&writes==11&&p.worker_bb80_attempted&&bb80==0x00ffffff);continue;}
        if(n==9){bad_check=checks+1;assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-EIO&&s31_icg_bench_fault&&writes==9&&!p.worker_data_attempted);continue;}
        if(n==10){bb_write_mask=U32_MAX;assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-EIO&&s31_icg_bench_fault&&writes==11&&p.worker_bb80_attempted&&bb80==U32_MAX);continue;}
        assert(!call(S31_PHY_WORKER_CLOCK_PAIR,NULL)&&writes==11&&fe[0x400/4]==0x1e7&&bb80==0x3fffffff);
        assert(call(S31_PHY_WORKER_CLOCK_PAIR,NULL)==-EALREADY);
        now=1000;
        if(n==5){bb80=1;assert(s31_worker_clock_pair_restore(&p)==-EIO&&writes==11&&p.worker_bb80_attempted);continue;}
        if(n==6){bad_check=checks+1;assert(s31_worker_clock_pair_restore(&p)==-EIO&&writes==11&&p.worker_bb80_attempted);continue;}
        assert(!s31_worker_clock_pair_restore(&p)&&writes==13&&fe[0x400/4]==0x187&&!bb80);
        assert(!s31_worker_fe_clock_restore(&p)&&writes==14);
        assert(!s31_worker_rf_restore(&p)&&writes==15);
    }
    puts("S31_WORKER_CLOCK_PAIR_MODEL_PASS fixed FE DATA/BB pair; partial expiry, drift, order and grant loss");

    static const enum bias_fault bit1_faults[]={
        BIAS_ECHO, BIAS_BUSY, BIAS_LATE, BIAS_DEADLINE, BIAS_GRANT,
        BIAS_CLOCK, BIAS_POWER, BIAS_ROUTE, BIAS_MARGIN,
    };
    const unsigned rf_through_rc=RF_FAULT_COUNT+OBS_CASE_COUNT-1+PBUS_CASE_COUNT+
        GROUP_CASE_COUNT+SW_CASE_COUNT+REG4_CASE_COUNT+POWERED_CASE_COUNT+ADC_CASE_COUNT+
        MASTER_CASE_COUNT+INVENTORY_CASE_COUNT-1+PARTIAL_CASE_COUNT-1+ANALOG_CASE_COUNT-1+
        TSENS_CASE_COUNT-1+MEASURE_CASE_COUNT-1+RC_CASE_COUNT-1;
    const unsigned legacy_cases=rf_through_rc+FILTER_CASE_COUNT+RFPLL_CASE_COUNT+CAP_CASE_END+POST_CASE_END+SAR2_CASE_END+RX_CASE_END+ACTIVE_CASE_END+RX_ANALOG_END+MAC_END+POLICY_END+TX_END+RESPONSE_END+CLOCK_END+BASE_END+JOINT_END+STATE_END+RELOAD_END+ENABLE_END+ISO_END+WIN_END+SNIFF_END-17;
    const bool d75_only=argc==2 && !strcmp(argv[1], "--d75-only");
    const bool d92_only=argc==2 && !strcmp(argv[1], "--d92-only");
    const bool d94_only=argc==2 && !strcmp(argv[1], "--d94-only");
    const bool d93_only=d94_only || (argc==2 && !strcmp(argv[1], "--d93-only"));
    const unsigned d93_first=legacy_cases+D75_END+D78_END;
    for(unsigned release=(d75_only || d92_only || d93_only) ? 6 : 0;release<7;release++)
    for(unsigned control=0;control<(release?1u:2u);control++)
    for(unsigned scenario=d93_only ? d93_first : d92_only ? d93_first-2 : d75_only ? legacy_cases : 0;
        scenario<(release==6 ? d93_first+(d93_only ? D93_END : 0) :
        release==5 ? 33u : release==4 ? 22u : release==3 ? 33u :
        release==2 ? 21u : release ? 17u : 37+10*ARRAY_SIZE(bit1_faults));scenario++){
        unsigned d75_scenario=release==6 && scenario>=legacy_cases ? scenario-legacy_cases+1 : 0;
        unsigned legacy_scenario=d75_scenario ? legacy_cases-1 : scenario;
        bool filter=release==6 && legacy_scenario>=rf_through_rc;
        bool rfpll=filter && legacy_scenario>=rf_through_rc+FILTER_CASE_COUNT;
        bool frequency=rfpll && legacy_scenario>=rf_through_rc+FILTER_CASE_COUNT+RFPLL_CASE_COUNT;
        unsigned n=filter ? rf_through_rc-(RC_CASE_COUNT-1) : scenario;
        unsigned int next=control?S31_PHY_WORKER_BIAS_CTRL:S31_PHY_WORKER_BIAS_BIT1;
        u32 reference[S31_ANA_OBS_COUNT]={S31_ANA_DATE_ID,0,0x00c00866,
                                     0x07000000,0x06000000,0x40000001,0x2d,4,0x42};
        ready();
        if(release)pmu[0x208/4]=p.ana_power_expected=0xc0000000;
        if(release>=2){
            p.runtime_bbpll_m0=true;
            reference[1]=reference[2]=p.bbpll_compare_latch[0]=p.bbpll_compare_latch[1]=0x00c10866;
        }
        x=0;assert(!call(S31_PHY_WORKER_CLEAR_BB,&x));
        for(unsigned j=0;j<2;j++){
            assert(!call(S31_PHY_WORKER_READ_FE,&x));x=stages[j];
            assert(!call(S31_PHY_WORKER_FORCE_FE,&x));
        }
        assert(!call(S31_PHY_WORKER_FREQ_RESET,NULL));
        assert(!call(S31_PHY_WORKER_FREQ_DISABLE,NULL));
        assert(!call(S31_PHY_WORKER_ANA_IDLE,NULL));
        assert(!call(S31_PHY_WORKER_READ_XTAL,&x));
        assert(!call(S31_PHY_WORKER_SET_XTAL,&x));
        fe[0x800/4]=1;fe[0x400/4]=0x187;sys[0x14/4]=BIT(10);
        pmu[0x1c/4]=0x5dc00000;ana[0x18/4]=0x2100e408;
        bb80=0;bb_write_mask=0x3fffffff;
        assert(!call(S31_PHY_WORKER_READ_RF,&x));x|=4;
        assert(!call(S31_PHY_WORKER_SET_RF,&x));
        assert(!call(S31_PHY_WORKER_CLOCK_PREFLIGHT,NULL));
        assert(!call(S31_PHY_WORKER_FE_CLOCK,NULL));
        assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-ENOTTY);
        p.worker_bias_read=true;
        assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EINVAL && writes==9);
        assert(!call(S31_PHY_WORKER_CLOCK_PAIR,NULL));
        model_ana=true;p.runtime_enabled=true;
        memcpy(p.held_ana,reference,sizeof(reference));
        ana[0x3c/4]=reference[0];ana[0]=reference[1];ana[1]=reference[2];
        ana[2]=reference[3];ana[3]=reference[4];ana[0x14/4]=reference[5];
        ana[0x1c/4]=reference[6];ana[0x20/4]=reference[7];ana[0x2c/4]=reference[8];

        assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-ENOTTY && !ana_writes);
        if(release){
            assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-ENOTTY && !ana_writes);
            assert(call(S31_PHY_WORKER_BIAS_CTRL,NULL)==-ENOTTY && !ana_writes);
        }
        if(!release && n>=15){
            p.worker_bias_test=true;
            assert(call(next,NULL)==-ENOTTY && !ana_writes);
            if(n>=34) {
                p.worker_bias_bit1=!control;p.worker_bias_ctrl=control;
                assert(call(control?S31_PHY_WORKER_BIAS_BIT1:S31_PHY_WORKER_BIAS_CTRL,NULL)==-ENOTTY && !ana_writes);
                assert(call(next,NULL)==-EINVAL && !ana_writes);
                current=&foreign;
                assert(call(next,NULL)==-EPERM && !ana_writes);
                current=&tg;
                s31_worker_owner=NULL;
                assert(call(next,NULL)==-ENODEV && !ana_writes);
                s31_worker_owner=&w;
            }
            assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EINVAL && !ana_writes);
            current=&foreign;
            assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EPERM && !ana_writes);
            current=&tg;
            s31_worker_owner=NULL;
            assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-ENODEV && !ana_writes);
            s31_worker_owner=&w;
            ++w.generation;
            assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-ESTALE && !ana_writes);
            --w.generation;
        }

        assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-ENOTTY && !ana_writes);
        if (release==6) {
            p.worker_rf_pwr=p.worker_bias_vendor=true;
            assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EINVAL);
            assert(!call(S31_PHY_WORKER_BIAS_READ,NULL) && w.bias_read_seen);
            model_vendor=model_trial=true;
            ana_writes=ana_commands=0;
            rf_fault=n<RF_FINAL_CASES?n:RF_OK;
            if (n>=RF_FAULT_COUNT+OBS_CASE_COUNT-1) {
                p.worker_rf_observe=p.worker_pbus_read=p.worker_pbus_inverse=true;
                pbus_case=n-(RF_FAULT_COUNT+OBS_CASE_COUNT-1);
                if (pbus_case>=PBUS_CASE_COUNT) {
                    p.worker_pbus_group=true;
                    group_case=pbus_case-PBUS_CASE_COUNT;
                    pbus_case=PBUS_OK;
                    if (group_case>=GROUP_CASE_COUNT) {
                        sw_case=group_case-GROUP_CASE_COUNT;
                        group_case=GROUP_OK;
                        if (sw_case>=SW_CASE_COUNT) {
                            p.worker_bbpll_reg4=true;
                            reg4_case=sw_case-SW_CASE_COUNT;
                            sw_case=reg4_case==REG4_NO_TIMING?SW_SHORT:SW_OK;
                            if (reg4_case>=REG4_CASE_COUNT) {
                                p.worker_powered_reg4=true;
                                powered_case=reg4_case-REG4_CASE_COUNT;
                                reg4_case=REG4_OK;
                                final_case=FINAL_VARIATION;
                                if (powered_case>=POWERED_CASE_COUNT) {
                                    p.worker_adc_digital=true;
                                    adc_case=powered_case-POWERED_CASE_COUNT;
                                    powered_case=POWERED_OK;
                                    if (adc_case>=ADC_CASE_COUNT) {
                                        p.worker_master_trial=true;
                                        master_case=adc_case-ADC_CASE_COUNT;
                                        adc_case=ADC_OK;
                                        if (master_case>=MASTER_CASE_COUNT) {
                                            inventory_case=master_case-MASTER_CASE_COUNT+1;
                                            if (inventory_case>=INVENTORY_CASE_COUNT) {
                                                partial_case=inventory_case-INVENTORY_CASE_COUNT+1;
                                                inventory_case=INVENTORY_OFF;
                                                p.worker_pwdet_fe_partial=true;
                                                if (partial_case>=PARTIAL_CASE_COUNT) {
                                                    analog_case=partial_case-PARTIAL_CASE_COUNT+1;
                                                    if (analog_case>=ANALOG_CASE_COUNT) {
                                                        tsens_case=analog_case-ANALOG_CASE_COUNT+1;
                                                        if (tsens_case>=TSENS_CASE_COUNT) {
                                                            measure_case=tsens_case-TSENS_CASE_COUNT+1;
                                                            tsens_case=TSENS_NOOP;
                                                            b.tsens=&measure_ctrl;
                                                            if (measure_case>=MEASURE_CASE_COUNT) {
                                                                rc_case=measure_case-MEASURE_CASE_COUNT+1;
                                                                measure_case=rc_case==RC_TSENS_INCONCLUSIVE ?
                                                                    MEASURE_READY_BASELINE : MEASURE_STABLE;
                                                                p.worker_rc=true;
                                                                p.dev=&p;
                                                                if (rc_case!=RC_NO_OWNER)
                                                                    s31_owner_dev=p.dev;
                                                                if (rc_case==RC_PRESET) {
                                                                    rc_regs[15]=0x0f;
                                                                    rc_regs[17]=0xf5;
                                                                    rc_regs[19]=0xe7;
                                                                    rc_gate=0xa5;
                                                                }
                                                            }
                                                        }
                                                        analog_case=ANALOG_OK;
                                                        p.worker_tsens_dac=true;
                                                    }
                                                    partial_case=PARTIAL_OK;
                                                    p.worker_analog_inventory=true;
                                                    b.lp_aon=analog_case==ANALOG_NO_MAP?NULL:&aon;
                                                    b.lp_peri=lp_peri;
                                                }
                                            }
                                            master_case=MASTER_OK;
                                            p.worker_pwdet_fe_inventory=true;
                                        }
                                        if (master_case==MASTER_LATCH)
                                            powered_result=0x00730466;
                                    }
                                    if (adc_case==ADC_MASK)
                                        powered_result=0x00670466;
                                    if (adc_case==ADC_FINAL_HEALTH)
                                        reg4_case=REG4_HEALTH;
                                }
                                if (powered_case==POWERED_CHANGED)
                                    powered_result=0x001d0466;
                                if (powered_case==POWERED_SHORT_LEASE)
                                    now=2300-1000;
                                if (powered_case==POWERED_NO_SW)
                                    sw_case=SW_SHORT;
                                if (powered_case==POWERED_FINAL_HEALTH)
                                    reg4_case=REG4_HEALTH;
                                if (powered_case==POWERED_RF_OFF)
                                    rf_fault=RF_POWER_OFF;
                                if (powered_case==POWERED_BIAS)
                                    rf_fault=RF_BIAS_LATCH;
                            }
                            if (reg4_case==REG4_STATUS_CHANGED)
                                final_case=FINAL_CHANGED;
                            if (reg4_case==REG4_STATUS_VARIATION)
                                final_case=FINAL_VARIATION;
                            if (reg4_case==REG4_SHORT_LEASE)
                                now=2300-980;
                        }
                        p.worker_sw_timing=true;
                        r.deadline_ms=rc_case ? (rc_case==RC_LEASE_SHORT ? 4000 : 5500) : measure_case?4000:tsens_case?3100:partial_case?2700:2300;
                        if (filter) {
                            setup_filter(rfpll ? 29 : legacy_scenario-rf_through_rc);
                            p.worker_filter=true;
                            r.deadline_ms=filter_case==FILTER_SHORT ? 7920 : 10000;
                            if (rfpll) {
                                if (frequency)
                                    freq_case=legacy_scenario-rf_through_rc-FILTER_CASE_COUNT-RFPLL_CASE_COUNT;
                                if (freq_case>=CAP_CASE_END) {
                                    post_case=freq_case-CAP_CASE_END+1;
                                    if (post_case>=POST_CASE_END) {
                                        sar2_case=post_case-POST_CASE_END+1;
                                        if (sar2_case>=SAR2_CASE_END) {
                                            rx_case=sar2_case-SAR2_CASE_END+1;
                                            if (rx_case>=RX_CASE_END) {
                                                active_case=rx_case-RX_CASE_END+1;
                                                rx_case=RX_OK;
                                                if (active_case>=ACTIVE_CASE_END) {
                                                    analog_rx_case=active_case-ACTIVE_CASE_END+1;
                                                    if (analog_rx_case>=RX_ANALOG_END) {
                                                        mac_case=analog_rx_case-RX_ANALOG_END+1;
                                                        if (mac_case>=MAC_END) {
                                                            policy_case=mac_case-MAC_END+1;
                                                            if (policy_case>=POLICY_END) {
                                                                tx_case=policy_case-POLICY_END+1;
                                                                if (tx_case>=TX_END) {
                                                                    response_case=tx_case-TX_END+1;
                                                                    if (response_case>=RESPONSE_END) {
                                                                        clock_case=response_case-RESPONSE_END+1;
                                                                        if (clock_case>=CLOCK_END) {
                                                                            base_case=clock_case-CLOCK_END+1;
                                                                            if (base_case>=BASE_END) {
                                                                                joint_case=base_case-BASE_END+1;
                                                                                if (joint_case>=JOINT_END) {
                                                                                    state_case=joint_case-JOINT_END;
                                                                                    if (state_case>=STATE_END) {
                                                                                        reload_case=state_case-STATE_END+1;
                                                                                        if (reload_case>=RELOAD_END) {
                                                                                            enable_case=reload_case-RELOAD_END+1;
                                                                                            if (enable_case>=ENABLE_END) {
                                                                                                iso_case=enable_case-ENABLE_END+1;
                                                                                                if (iso_case>=ISO_END) {
                                                                                                    window_case=iso_case-ISO_END+1;
                                                                                                    if (window_case>=WIN_END) {
                                                                                                        sniffer_case=window_case-WIN_END+1;
                                                                                                        window_case=REL_OK;
                                                                                                    }
                                                                                                    iso_case=window_skipped() ? ISO_DESC_AFTER : ISO_OK;
                                                                                                }
                                                                                                enable_case=ENABLE_OK;
                                                                                            }
                                                                                            reload_case=enable_case==ENABLE_NO_RELOAD ?
                                                                                                RELOAD_PREP_BASELINE : RELOAD_PREP_OK;
                                                                                        }
                                                                                        state_case=STATE_OK;
                                                                                    }
                                                                                    joint_case=JOINT_OK;
                                                                                    p.worker_rfpll_ch7=true;
                                                                                }
                                                                                base_case=BASE_LOW;
                                                                            }
                                                                            clock_case=CLOCK_SURVEY;
                                                                        }
                                                                        response_case=clock_case==CLOCK_BLOCKED ?
                                                                            POLICY_UNSTABLE : POLICY_OK;
                                                                    }
                                                                    tx_case=response_case==RESPONSE_BLOCKED_TX ? POLICY_UNSTABLE :
                                                                        response_case==RESPONSE_BLOCKED_POLICY ? TX_BLOCKED : POLICY_OK;
                                                                }
                                                                policy_case=tx_case==TX_BLOCKED ?
                                                                    POLICY_UNSTABLE : POLICY_OK;
                                                            }
                                                            mac_case=MAC_D51_OK;
                                                        }
                                                        analog_rx_case=RX_ANALOG_SKIP_NOISE;
                                                    }
                                                    active_case=ACTIVE_NONE;
                                                }
                                            }
                                            sar2_case=rx_case==RX_SAR2_FAIL ? SAR2_BAD_CODE : SAR2_PROGRAM;
                                        }
                                        post_case=POST_OK;
                                    }
                                    freq_case=CAP_LOW;
                                }
                                setup_rfpll(frequency ? (freq_case==FREQ_CHGP_FAIL ? RFPLL_TIMEOUT : RFPLL_HIGH) :
                                            legacy_scenario-rf_through_rc-FILTER_CASE_COUNT);
                                p.worker_rfpll=true;
                                r.deadline_ms=rfpll_case==RFPLL_SHORT ? 12920 : 15000;
                                if (frequency) {
                                    p.worker_rfpll_freq=true;
                                    p.worker_rfpll_cap=freq_case>=CAP_HIGH && freq_case<CAP_LEGACY_80;
                                    if (freq_case==CAP_HIGH || freq_case==CAP_LEGACY_80)
                                        measure_case=MEASURE_BASELINE;
                                    if (freq_case==CAP_TSENS_FF)
                                        measure_case=MEASURE_MIXED_EXTREME;
                                    r.deadline_ms=freq_case==FREQ_SHORT ? 20920 : 23000;
                                    if (post_case) {
                                        p.worker_post_cap=true;
                                        r.deadline_ms=25000;
                                        if (sar2_case) {
                                            p.worker_sar2_xtal=true;
                                            r.deadline_ms=25400;
                                            if (rx_case) {
                                                p.worker_rx_bootstrap=true;
                                                r.deadline_ms=29400;
                                                if (active_case || analog_rx_case) {
                                                    p.worker_rx_active=true;
                                                    p.worker_rx_analog=analog_rx_case!=0;
                                                    p.worker_rx_noise=p.worker_rx_analog &&
                                                        analog_rx_case!=RX_ANALOG_SKIP_NOISE;
                                                    if (analog_rx_case==RX_ANALOG_SKIP_NOISE) {
                                                        b.rx_noise[0]=b.rx_noise[1]=NULL;
                                                        p.worker_rx_dma=true;
                                                    }
                                                    r.deadline_ms=analog_rx_case ? 31150 : 29650;
                                                    if (mac_case) {
                                                        p.worker_mac_rx=true;
                                                        r.deadline_ms+=2000;
                                                        if (policy_case) {
                                                            p.worker_mac_policy=true;
                                                            r.deadline_ms+=S31_MAC_POLICY_MS;
                                                            if (tx_case) {
                                                                p.worker_mac_tx=true;
                                                                r.deadline_ms+=S31_MAC_TX_MS;
                                                                if (response_case) {
                                                                    p.worker_mac_response=true;
                                                                    r.deadline_ms+=S31_MAC_RESPONSE_MS;
                                                                    if (clock_case) {
                                                                        p.worker_mac_clock=true;
                                                                        p.worker_mac_rx_survey=survey_enabled();
                                                                        p.worker_mac_on_base=base_case!=0;
                                                                        p.worker_mac_on_rx_analog=joint_case!=0;
                                                                        p.worker_mac_on_rx_state=state_case!=0;
                                                                        p.worker_mac_on_rx_reload=reload_case!=0;
                                                                        p.worker_mac_on_rx_format=reload_prep();
                                                                        p.worker_mac_on_rx_enable=enable_case!=0;
                                                                        p.worker_mac_on_rx_window=window_case!=0;
                                                                        p.worker_mac_on_rx_release=release_case();
                                                                        p.worker_mac_on_rx_sniffer=sniffer_case!=0;
                                                                        p.worker_mac_on_tx_isolation=iso_case!=0;
                                                                        p.b->granted=true;
                                                                        p.b->runtime_owner=&p;
                                                                        p.journal.expected[0]=0x003be5ff;
                                                                        r.session.handle=(struct s31_cal_handle){&r.session,1};
                                                                        r.session.lease.live=r.session.handle;
                                                                        r.deadline_ms+=s31_worker_mac_clock_ms(&p);
                                                                    }
                                                                }
                                                            }
                                                        }
                                                        sys[0x14/4]=mac_case==MAC_GUARD ?
                                                            0x003be7ff : 0x003be5ff;
                                                        memcpy(mac_regs, mac_baseline, sizeof(mac_regs));
                                                        if (mac_case==MAC_BAD_CTRL)
                                                            mac_regs[0]=MAC_DISABLED_CTRL;
                                                        if (mac_case==MAC_RELOAD)
                                                            mac_regs[0]|=BIT(0);
                                                        if (mac_case==MAC_BAD_BASE)
                                                            mac_regs[1]=0;
                                                        if (mac_case==MAC_BAD_WINDOW)
                                                            mac_regs[5]=4;
                                                        if (mac_case==MAC_ALL_ONES)
                                                            mac_regs[7]=U32_MAX;
                                                    }
                                                    if (active_case!=ACTIVE_ALREADY_ENABLED)
                                                        rx_agc[0x30/4]|=BIT(29);
                                                }
                                                fe[0x844/4]=0xabc12345;
                                                if (rx_case==RX_PULSE)
                                                    rx_agc[0x02c/4]|=BIT(23);
                                            }
                                            if (sar2_case==SAR2_SKIP)
                                                sar2_code=0xb7;
                                        }
                                    }
                                }
                                if (rfpll_case==RFPLL_FILTER_FAIL)
                                    filter_case=FILTER_READBACK;
                            }
                            if (filter_case==FILTER_INCONCLUSIVE)
                                measure_case=MEASURE_READY_BASELINE;
                        }
                        ana[0x24/4]=ana[0x28/4]=0x42;
                        p.held_ana[S31_ANA_OBS_SW0]=p.held_ana[S31_ANA_OBS_SW1]=0x42;
                    }
                    if (group_case==GROUP_INITIAL_SHORT)
                        now=r.deadline_ms-940;
                }
                for (unsigned i=0;i<ARRAY_SIZE(pbus_offsets);i++)
                    fe[pbus_offsets[i]/4]=i<7?pbus_words[i]:0;
                fe[0x884/4]=0x5ffa0000;
                if (pbus_case==PBUS_PREFLIGHT)
                    fe[0x89c/4]=1;
                if (pbus_case==PBUS_SHORT_LEASE)
                    now=r.deadline_ms-700;
            } else if (n>=RF_FAULT_COUNT) {
                observation_case=n-RF_FAULT_COUNT+1;
                p.worker_rf_observe=true;
                p.worker_pbus_read=observation_case>=OBS_PBUS_OK;
                if (observation_case==OBS_OFF)
                    rf_fault=RF_POWER_OFF;
                if (observation_case==OBS_INVERSE)
                    rf_fault=RF_INVERSE;
                if (observation_case==OBS_BAD_SDM)
                    rf_fault=RF_BAD_SDM;
                if (observation_case==OBS_ADMISSION)
                    now=r.deadline_ms-530;
            } else if (n>=RF_FINAL_CASES) {
                final_case=n-RF_FINAL_CASES;
            }
            if (final_case==FINAL_CHANGED)
                final_result=0x00c20866;
            if (final_case==FINAL_STABLE_OTHER) {
                final_result=0x00c30866;
                final_initial=final_result;
                p.held_ana[S31_ANA_OBS_CTRL0]=p.held_ana[S31_ANA_OBS_CTRL1]=final_result;
                p.bbpll_compare_latch[0]=p.bbpll_compare_latch[1]=final_result;
                ana[0]=ana[1]=final_result;
            }
            if (final_case==FINAL_SHORT_LEASE)
                now=r.deadline_ms-410;
            u32 held_before[S31_ANA_OBS_COUNT];
            memcpy(held_before,p.held_ana,sizeof(held_before));
            switch (rf_fault) {
            case RF_BASELINE: pmu[0x184/4]=1; break;
            case RF_NO_BB_I2C: pmu[0x1c8/4]^=BIT(28); break;
            case RF_HP_POWER: pmu[0x1c/4]^=1; break;
            case RF_PERI: pmu[0x208/4]^=BIT(31); break;
            case RF_INVERSE: bias_fault=BIAS_ECHO; trial_fault_at=19; break;
            default: break;
            }
            if (partial_case) {
                for (unsigned i=0;i<ARRAY_SIZE(inventory_offsets);i++) {
                    if (inventory_offsets[i]!=0x448)
                        fe[inventory_offsets[i]/4]=partial_entry[i];
                }
            }
            if (analog_case) {
                fe[0x80c/4]=0x12340800;
                aon=2;
                model_tsens_clk=BIT(30);
            }
            if (tsens_case) {
                fe[0x80c/4]=tsens_case==TSENS_BASELINE ? 0 : 0x1c000;
                aon=model_tsens_clk=0;
                if (tsens_case==TSENS_NOOP)
                    tsens_data=0xaf;
            }
            if (measure_case) {
                tsens_data=0x2f;
                measure_ctrl=(freq_case==CAP_HIGH || freq_case==CAP_LEGACY_80) ?
                    0x00819080 : 0x0081905a;
                if (measure_case==MEASURE_SAMPLE_ACTIVE)
                    measure_ctrl|=BIT(9);
                measure_clk=0x00800200;
                measure_int=BIT(4) | (measure_case==MEASURE_MASK_CLEAR ? 0 : BIT(0));
                measure_rate=20;
                measure_wake=BIT(29)|(0xffu<<14);
                if (measure_case==MEASURE_WAKE_ACTIVE)
                    measure_wake|=BIT(30);
                if (measure_case==MEASURE_OTHER_WAKE_CONFIG)
                    measure_wake=BIT(31)|BIT(29)|(0x71u<<14)|0x2a;
            }
            if (d75_scenario) {
                d78_case=d75_scenario>=D75_END ? d75_scenario-D75_END+1 : 0;
                if (d78_case>=D78_END) {
                    p.worker_mac_rx_format_d92=d94_only || (d78_case>D78_END && !d93_only);
                    d78_case=D78_OK;
                    p.rx_dma_capacity=S31_RX_DMA_CAPACITY_1700;
                }
                d75_case=d78_case ? D75_OK : d75_scenario;
                if (d93_only) {
                    static const unsigned d75_cases[]={
                        D75_OK, D75_DROP_ENABLE, D75_DROP_DISABLE, D75_PARTIAL_ENABLE, D75_PARTIAL_ENABLE,
                    };

                    d93_case=scenario-d93_first;
                    p.worker_mac_rx_beacon_reload_d93=true;
                    d75_case=d75_cases[d93_case];
                }
                p.worker_mac_on_rx_d78=!!d78_case;
                assert(window_case==REL_OK && iso_case==ISO_OK);
                sniffer_case=0;
                p.worker_mac_on_rx_sniffer=false;
                p.worker_mac_on_rx_d71=p.worker_mac_on_rx_d72=p.worker_mac_on_rx_d73=true;
                p.worker_mac_on_rx_d74=p.worker_mac_on_rx_d75=true;
                p.worker_mac_on_rx_phy_snapshot=p.worker_mac_on_rx_lp_route=p.worker_mac_on_rx_lp_root=true;
                p.journal.check=s31_runtime_clock_check;
                p.journal.expected[S31_PREP_LP]=lp[8]=S31_LPCON_D71_STATE_MAP;
                lp[3]=0; lp[6]=4; lp[7]=4;
                pmu[0xd0/4]=0x40000000;
                b.hp=&b;
                b.timg0=d75_timg;
                b.timg_tee=d75_access_words;
                b.timg_pms_self=d75_access_words+1;
                b.timg_pms_timer=d75_access_words+2;
                d75_timg[0xf8/4]=0x02209142;
                d75_timg[0xfc/4]=0x70000000;
                d75_timg[0]=d75_timg[0x24/4]=0x60002000;
                d75_timg[0x68/4]=0x11000;
                d75_timg[0x80/4]=0xffffff98;
            }
            long rc=call(S31_PHY_WORKER_BIAS_VENDOR,NULL);
            if (d78_case==D78_PREPIN) {
                assert(rc==-EIO && window_summary==1 && d78_logs==1);
                assert(!d75_mpdu_claimed && !d75_mpdu_mapped && !d78_claimed && !d78_mapped);
                assert(!d75_mpdu_reads && !d78_reads && !p.mac_clock_attempted);
                puts("D78_PAIRED_OBSERVER_MODEL_PASS");
                if (d75_only)
                    return 0;
                continue;
            }
            if (d75_scenario) {
                bool inverse=d75_case==D75_OK || d75_case==D75_DROP_SET || d75_case==D75_DROP_ENABLE;
                unsigned mac_stores_expected=d75_case==D75_OK || d75_case==D75_DROP_DISABLE ||
                    d75_case==D75_DROP_RESTORE ? 2 :
                    d75_case==D75_DROP_ENABLE || d75_case==D75_PARTIAL_ENABLE ? 1 : 0;
                unsigned bb_stores_expected=d75_case==D75_OK || d75_case==D75_DROP_ENABLE ||
                    d75_case==D75_DROP_RESTORE ? 2 : 1;

                assert(d75_timg_reads==5 && window_summary==1 && !dma_frees);
                bool mpdu_unavailable=d78_case==D78_MPDU_CLAIM || d78_case==D78_MPDU_MAP;
                bool brx_unavailable=d78_case==D78_BRX_CLAIM || d78_case==D78_BRX_MAP;

                assert(d75_mpdu_claimed==!mpdu_unavailable && !d75_mpdu_mapped &&
                       p.mac_clock_attempted==2);
                assert(d78_claimed==(d78_case && !brx_unavailable) && !d78_mapped);
                assert(d78_logs==!!d78_case);
                assert(d78_reads==(d78_case && !mpdu_unavailable && !brx_unavailable &&
                                  d78_case!=D78_MPDU_CUTOFF &&
                                  d75_case!=D75_DROP_ENABLE && d75_case!=D75_PARTIAL_ENABLE));
                assert(d75_bb_stores==bb_stores_expected && window_stores==mac_stores_expected);
                assert(d75_lp_stores==(inverse ? 6u : 3u));
                assert(release_verified==(inverse ? 2u : 1u));
                assert(sys[0x18/4]==(inverse ? 0u : 2u));
                assert(d75_mpdu_reads==(!mpdu_unavailable && !brx_unavailable &&
                       (d75_case==D75_OK || d75_case==D75_DROP_DISABLE || d75_case==D75_DROP_RESTORE)));
                assert(rc==(d75_case==D75_OK ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                assert(s31_icg_bench_fault && r.session.lease.phase==S31_CAL_QUARANTINED);
                unsigned stopped=writes;
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO && writes==stopped);
                fprintf(stderr,"D75 nested case=%u rc=%ld BB=%u MAC=%u LP=%u MPDU=%u\n",
                        d75_case,rc,d75_bb_stores,window_stores,d75_lp_stores,d75_mpdu_reads);
                if (p.rx_dma_capacity==S31_RX_DMA_CAPACITY_1700) {
                    u8 expected[S31_RX_DMA_DESC_BYTES];

                    assert(s31_rx_dma_build(expected,mac_dma_handle(),
                                            mac_dma_handle()+S31_RX_DMA_DESC_BYTES));
                    for (unsigned i=0;i<S31_RX_DMA_COUNT;i++)
                        s31_rx_dma_put_word(expected+i*S31_RX_DMA_DESC_SIZE,0x81a906a4);
                    assert(!memcmp(dma_block,expected,sizeof(expected)));
                    for (unsigned i=sizeof(expected);i<sizeof(dma_block);i++)
                        assert(!dma_block[i]);
                    if (d93_only) {
                        static const u32 final_ctrl[]={
                            MAC_DISABLED_CTRL, MAC_DISABLED_CTRL, MAC_D93_ACTIVE_CTRL,
                            MAC_ORIGINAL_CTRL, 0x0805b000,
                        };

                        if (d94_only) {
                            bool restored=d93_case==D93_OK || d93_case==D93_DROP_ENABLE;

                            assert(p.worker_mac_rx_format_d92);
                            assert(d92_stores==(restored ? 2u : 1u));
                            assert(reload_regs[1]==(restored ? 0x00280100 : 0x00280101));
                        } else {
                            assert(!d92_stores && reload_regs[1]==0x00280100);
                        }
                        assert(mac_regs[0]==final_ctrl[d93_case] && window_logs==2);
                        if (d93_case==D93_END-1) {
                            puts(d94_only ?
                                 "D94_COMBINED_RX_MODEL_PASS exact stores, dropped edges, partial enable, pinning and no replay" :
                                 "D93_BEACON_RELOAD_MODEL_PASS exact stores, dropped edges, partial enable, pinning and no replay");
                            return 0;
                        }
                    } else if (p.worker_mac_rx_format_d92) {
                        assert(d92_stores==2 && reload_regs[1]==0x00280100);
                        puts("D92_NESTED_WINDOW_MODEL_PASS");
                        if (d92_only)
                            return 0;
                    } else {
                        assert(!d92_stores);
                        puts("D90C_NESTED_WINDOW_MODEL_PASS");
                    }
                }
                if (d75_case==D75_END-1)
                    puts("D75_NESTED_GUARD_MODEL_PASS");
                continue;
            }
            if (frequency) {
                unsigned stopped=writes;
                unsigned programmed=FREQ_PROGRAM_COUNT;

                if (post_case) {
                    assert(post_logs==1 && cap_logs==1 && freq_logs==1);
                    assert(post_writes==(post_case==POST_GUARD ? 12 : 45));
                    assert(post_reads==(post_case==POST_GUARD ? 0 :
                                       post_case==POST_BAD_RAM ? 21 : 45));
                    assert(post_fe_writes==(post_case==POST_OK ? 4 :
                                           post_case==POST_BAD_FE ? 3 : 0));
                    bool prepared=post_case==POST_OK && (!sar2_case || sar2_success());

                    if (rx_case) {
                        static const unsigned stores[] = {
                            [RX_OK] = 339, [RX_DATA_READBACK] = 2,
                            [RX_CTRL_READBACK] = 4, [RX_GRANT] = 4,
                            [RX_DEADLINE] = 4, [RX_FE_GUARD] = 316,
                            [RX_BB_READBACK] = 326, [RX_PULSE] = 0,
                            [RX_SAR2_FAIL] = 0,
                        };

                        assert(rx_logs==(rx_case!=RX_SAR2_FAIL));
                        assert(rx_stores==stores[rx_case]);
                        prepared=prepared && rx_case==RX_OK;
                    }
                    if (active_case) {
                        static const unsigned stores[] = {
                            [ACTIVE_OK] = 6, [ACTIVE_ALREADY_ENABLED] = 6,
                            [ACTIVE_CLOCK_READBACK] = 1, [ACTIVE_PULSE_READBACK] = 3,
                            [ACTIVE_TX_DRIFT] = 3, [ACTIVE_GRANT] = 4,
                            [ACTIVE_LEASE] = 4, [ACTIVE_PHASE] = 4,
                            [ACTIVE_RESTORE_READBACK] = 6,
                        };
                        bool success=active_case==ACTIVE_OK || active_case==ACTIVE_ALREADY_ENABLED;

                        assert(active_logs==1 && active_stores==stores[active_case]);
                        assert(!(active_coverage & BIT(active_case)));
                        active_coverage |= BIT(active_case);
                        if (success) {
                            assert(fe[0x890/4]==0x00800a50 && !p.worker_rx_clock_on);
                            assert(rx_agc[0x30/4]==(active_case==ACTIVE_ALREADY_ENABLED ?
                                                   0x92222345 : 0xb2222345));
                            assert(rx_agc[0x2c/4]==0x3256cf01);
                        } else {
                            assert(p.worker_rx_clock_on==(active_case!=ACTIVE_CLOCK_READBACK));
                        }
                        prepared=prepared && success;
                    }
                    if (analog_rx_case) {
                        static const unsigned stores[] = { 0, 43, 4, 12, 30, 24, 35, 20 };
                        static const unsigned samples[] = { 0, 3, 1, 1, 3, 2, 3, 1 };
                        bool success=analog_rx_case==RX_ANALOG_OK ||
                            analog_rx_case==RX_ANALOG_SKIP_NOISE;
                        /* Independent fault oracle: D56 faults after an edge retain DMA. */
                        bool pinned=mac_dma_pinned() || clock_case==CLOCK_OK ||
                            (clock_case>=CLOCK_CAC && clock_case<CLOCK_PRE) ||
                            (clock_case>CLOCK_PRE && clock_case<CLOCK_SURVEY) ||
                            (survey_enabled() && clock_case!=CLOCK_SURVEY_MAP &&
                             clock_case!=CLOCK_SURVEY_CLAIM && !state_preflight());
                        if (dma_allocs != p.worker_rx_dma || dma_frees + pinned != dma_allocs)
                            fprintf(stderr,"DMA ownership case=%u mac=%u response=%u alloc=%u free=%u expected_pin=%u attempted=%u verified=%u stores=%u grant_lost=%u\n",
                                    clock_case,mac_case,response_case,dma_allocs,dma_frees,pinned,
                                    p.mac_clock_attempted,p.mac_clock_verified,clock_stores,grant_lost);
                        assert(dma_allocs == p.worker_rx_dma && dma_frees + pinned == dma_allocs);

                        assert(analog_rx_noise_logs==(analog_rx_case==RX_ANALOG_NOISE_READBACK));
                        assert(analog_rx_logs==1 && active_logs==1);
                        assert(analog_rx_stores==stores[analog_rx_case]);
                        assert(analog_rx_raw==samples[analog_rx_case]);
                        if (!joint_case)
                            assert(p.rx_pbus.active!=success && p.worker_rx_clock_on!=success);
                        /* Joint failures intentionally retain the uncertain FE/PBUS state. */
                        if (success && (!joint_case || joint_success()) && (!window_case || window_success())) {
                            assert(fe[0x884/4]==0x5ffa0000 && fe[0x88c/4]==0x3ff87fff);
                            assert(fe[0x890/4]==(0x00800a50^(reload_case==RELOAD_FE_DRIFT ? BIT(10) : 0)) &&
                                   fe[0x894/4]==BIT(20));
                            assert(!fe[0x898/4] && !fe[0x89c/4] && !fe[0x8a0/4] && !fe[0x8a4/4]);
                            assert(rx_noise[0]==0x1356 && rx_noise[1]==0x2468);
                            assert(rx_agc[0x18/4]==0x92222345 &&
                                   rx_agc[0x30/4]==(window_case==WIN_GATE_ALREADY_ENABLED ? 0xc3c4bef5 : window_case ? 0xe3c4bef5 : 0xb2222345));
                            assert(rx_agc[0x2c/4]==(window_case ? 0x32404ffe : 0x3256cf01));
                        }
                        analog_rx_coverage|=BIT(analog_rx_case);
                        prepared=prepared && success;
                    }
                    if (mac_case) {
                        static const struct { unsigned reads, stores; } expected[MAC_END] = {
                            [MAC_OK]={60,7}, [MAC_DROP]={38,4}, [MAC_MISMATCH]={38,4},
                            [MAC_BAD_CTRL]={16,0}, [MAC_RELOAD]={16,0}, [MAC_BAD_BASE]={16,0},
                            [MAC_GRANT]={36,4}, [MAC_RESTORE]={44,5}, [MAC_ALL_ONES]={16,0},
                            [MAC_DISABLE_DROP]={20,1}, [MAC_DISABLE_MISMATCH]={20,1},
                            [MAC_WINDOW_READBACK]={24,2}, [MAC_WINDOW_RESTORE]={58,7},
                            [MAC_BAD_WINDOW]={16,0},
                            [MAC_D51_OK]={60,7}, [MAC_D51_WINDOW]={40,4},
                            [MAC_D51_OTHER_DMA]={38,4}, [MAC_D51_UNSTABLE]={38,4},
                            [MAC_D51_EXTRA_BITS]={38,4}, [MAC_D51_RESTORE]={44,5},
                            [MAC_D51_GUARD]={46,5}, [MAC_EXACT_WINDOW]={40,4},
                        };
                        bool success=mac_case==MAC_OK || mac_case==MAC_D51_OK;
                        u32 base=mac_case==MAC_GRANT || mac_case==MAC_RESTORE ||
                            mac_case==MAC_MISMATCH || mac_case==MAC_EXACT_WINDOW ? MAC_DMA_BASE :
                            mac_case==MAC_BAD_BASE ? 0 : MAC_ORIGINAL_BASE;
                        u32 ctrl=mac_case==MAC_RELOAD ? MAC_ORIGINAL_CTRL | BIT(0) :
                            mac_case==MAC_BAD_CTRL ||
                            (expected[mac_case].stores && mac_case!=MAC_DISABLE_DROP) ?
                            MAC_DISABLED_CTRL : MAC_ORIGINAL_CTRL;

                        if (mac_case>=MAC_D51_WINDOW && mac_case<=MAC_D51_RESTORE)
                            base=MAC_D51_BASE | (mac_case==MAC_D51_EXTRA_BITS ? BIT(23) : 0);
                        if (mac_case==MAC_D51_OTHER_DMA)
                            base=MAC_D51_BASE + MAC_OTHER_DMA_DELTA;
                        assert(mac_logs==1 && !mac_maps);
                        assert(mac_claims==(p.mac_clock_attempted ? 3 : 0));
                        assert(mac_reads==expected[mac_case].reads);
                        assert(mac_stores==expected[mac_case].stores && (base_case || mac_regs[1]==base) &&
                               (reload_case || mac_regs[0]==(ctrl^(joint_case==JOINT_CTRL ? BIT(31) : 0))));
                        if (joint_case && !reload_case)
                            assert(mac_regs[1]==(MAC_ORIGINAL_BASE^(joint_case==JOINT_BASE ? BIT(2) : 0)));
                        if (success && !base_case)
                            assert(!memcmp(mac_regs+1,mac_baseline+1,sizeof(mac_regs)-sizeof(u32)));
                        if (policy_case) {
                            unsigned expected_reads=policy_case>=POLICY_GUARD ? policy_case-POLICY_GUARD :
                                policy_case==POLICY_OK ? 2*snapshot_count() :
                                policy_case==POLICY_RX_ENABLED || policy_case==POLICY_LOCAL ||
                                policy_case==POLICY_LEASE ? 0 :
                                tx_phase && (policy_case==POLICY_UNSTABLE || policy_case==POLICY_ONES) ? 4 : 2;

                            assert(policy_reads==expected_reads && policy_summary_logs==1);
                            assert(!policy_claimed && !policy_mapped && dma_frees==!p.mac_clock_attempted);
                            assert(tx_phase==(tx_case && tx_case!=TX_BLOCKED));
                            assert(response_phase==(response_case && response_case!=RESPONSE_BLOCKED_TX &&
                                                    response_case!=RESPONSE_BLOCKED_POLICY));
                            if (response_case)
                                response_coverage|=BIT(response_case);
                            else if (tx_case)
                                tx_coverage|=BIT(tx_case);
                            else
                                policy_coverage|=BIT(policy_case);
                            success=policy_case==POLICY_OK;
                            if (clock_case) {
                                unsigned stores=clock_case==CLOCK_OK ||
                                    (clock_case>=CLOCK_CAC && clock_case<CLOCK_CAC_UNSTABLE) ? 3 :
                                    clock_case==CLOCK_CAC_UNSTABLE ? 2 :
                                    clock_case<CLOCK_DROP ? 0 : clock_case<CLOCK_PRE ?
                                    (clock_case-CLOCK_DROP)%3+1 : clock_case-CLOCK_PRE;

                                if (survey_enabled()) {
                                    stores=clock_case==CLOCK_SURVEY_MAP || clock_case==CLOCK_SURVEY_CLAIM ? 0 :
                                        clock_case==CLOCK_SURVEY_GRANT ? 2 : 3;
                                    assert(survey_reads==(state_preflight() ? 0 : clock_case==CLOCK_SURVEY_GRANT ? 1 :
                                           clock_case<=CLOCK_SURVEY_ONES ? 2*ARRAY_SIZE(survey_addrs) : 0));
                                }
                                if (state_preflight()) {
                                    stores=0;
                                    assert(!base_stores && !base_store_logs && !p.mac_on_base_attempted);
                                    assert(!base_rmbs && !base_wmbs && !joint_summary && !joint_stores);
                                    assert(dma_frees==1 && !mac_claims);
                                } else if (base_case) {
                                    unsigned verified=base_expected_stores();

                                    stores=base_success() || base_case==BASE_STAGE3_BAD ? 3 : 2;
                                    if (base_case>=BASE_FORWARD_BAD && base_case<=BASE_INVERSE_BAD)
                                        --verified;
                                    if (base_case==BASE_DESC_FORWARD || base_case==BASE_DESC_INVERSE ||
                                        base_case==BASE_GRANT_FORWARD || base_case==BASE_GRANT_INVERSE ||
                                        base_case==BASE_TIME_FORWARD || base_case==BASE_TIME_INVERSE)
                                        --verified;
                                    if (base_stores!=base_expected_stores() || base_store_logs!=base_stores)
                                        fprintf(stderr,"D58 case=%u stores=%u log=%u expected=%u rmb=%u wmb=%u\n",
                                                base_case,base_stores,base_store_logs,base_expected_stores(),base_rmbs,base_wmbs);
                                    assert(base_stores==base_expected_stores() && base_store_logs==base_stores);
                                    assert(p.mac_on_base_attempted==base_stores && p.mac_on_base_verified==verified);
                                    assert(!dma_frees && mac_claims==3);
                                    if (joint_case) {
                                        stores=joint_success() && !reload_case ? 3 : 2;
                                        assert(joint_summary==1);
                                        if (state_case>=STATE_FAULT) {
                                            const unsigned stores_at_checkpoint[]={0,20,20,JOINT_STORES};
                                            assert(joint_stores==stores_at_checkpoint[(state_case-STATE_FAULT)/STATE_FAULTS]);
                                        } else {
                                            assert(joint_stores==(joint_case==JOINT_OK ? JOINT_STORES :
                                                   joint_case==JOINT_ENTRY ? 0 : joint_case>=JOINT_DROP ?
                                                   joint_case-JOINT_DROP+1 : 20));
                                        }
                                        if (joint_success()) {
                                            assert(joint_checks==4 && joint_raw==3 && p.rx_pbus.commands==(window_case && window_analog && !window_success() ? 7 : 12));
                                            assert(joint_event_reads>=22);
                                            bool retained=window_case && window_analog && !window_success();
                                            assert(p.rx_pbus.active==retained && p.worker_rx_clock_on==retained);
                                        }
                                        joint_coverage|=1ULL<<joint_case;
                                        if (p.worker_rfpll_ch7) {
                                            assert(joint_case==JOINT_OK && freq_sdm[3]==0x31 &&
                                                   freq_sdm[4]==0x66 && freq_sdm[5]==0x66 && freq_sdm[6]==0xe3);
                                            if (!state_case)
                                                ch7_coverage=true;
                                        }
                                    }
                                    assert(sys[S31_MODEM_CLK_CONF1/4]==
                                           (clock_sequence[stores]^((joint_case==JOINT_CLOCK || window_case==REL_DAC_CLOCK) ? BIT(21) : 0)));
                                    if (!reload_case && base_success() && (!joint_case || joint_success()))
                                        assert(base_rmbs==4 && base_wmbs==1 && mac_regs[1]==MAC_ORIGINAL_BASE &&
                                               p.mac_clock_verified==3);
                                    base_coverage|=1ULL<<base_case;
                                }
                                assert(clock_stores==stores && clock_store_logs==stores && !clock_maps);
                                assert(clock_active==(clock_case!=CLOCK_BLOCKED));
                                assert(clock_summary_logs==clock_active);
                                assert(clock_word_logs==(clock_active && clock_case!=CLOCK_SURVEY_MAP &&
                                       clock_case!=CLOCK_SURVEY_CLAIM && !state_preflight() ? (stores+1)*18 : 0));
                                assert(p.mac_clock_attempted==stores);
                                assert(clock_claims==(stores ? clock_claim_count() : 0));
                                if (!base_case && (clock_case==CLOCK_OK || clock_case==CLOCK_SURVEY)) {
                                    assert(p.mac_clock_verified==3);
                                    assert(sys[S31_MODEM_CLK_CONF1/4]==clock_sequence[3]);
                                    assert(dma_allocs==1 && !dma_frees);
                                    for (unsigned phase=0;phase<4;phase++)
                                        for (unsigned i=0;i<18;i++)
                                            assert(clock_observed[phase][i]==2);
                                }
                                assert(!state_maps && state_claims==(state_case && stores ? 6 : 0));
                                assert(state_summary==!!state_case);
                                if (state_case>=STATE_FAULT) {
                                    unsigned reads=state_target();
                                    switch (state_fault()) {
                                    case STATE_UNSTABLE: case STATE_ONES: reads+=2; break;
                                    case STATE_GRANT: case STATE_DEADLINE: reads++; break;
                                    }
                                    assert(state_stopped && state_reads==reads && state_logs==reads/2);
                                } else {
                                    assert(state_reads==(state_case==STATE_OK && !state_preflight() ? 48 : 0));
                                    assert(state_logs==state_reads/2);
                                }
                                if (state_case)
                                    state_coverage|=1ULL<<state_case;
                                if (reload_case) {
                                    static const unsigned attempts[]={
                                        [RELOAD_OK]=4, [RELOAD_WINDOW_BAD]=1, [RELOAD_SIZE_BAD]=2,
                                        [RELOAD_BASE_BAD]=3, [RELOAD_GRANT]=1, [RELOAD_DEADLINE]=1,
                                        [RELOAD_STUCK]=4, [RELOAD_CTRL_DRIFT]=4, [RELOAD_QUEUE_DRIFT]=4,
                                        [RELOAD_RAW_ONES]=4, [RELOAD_RAW_UNSTABLE]=4,
                                        [RELOAD_DESC_DRIFT]=4, [RELOAD_FE_DRIFT]=1,
                                        [RELOAD_PREP_OK]=4, [RELOAD_PREP_BEFORE]=2, [RELOAD_PREP_DROP]=2,
                                        [RELOAD_PREP_DRIFT]=2, [RELOAD_PREP_PAIR]=2,
                                        [RELOAD_PREP_GRANT]=2, [RELOAD_PREP_DEADLINE]=2,
                                    };
                                    unsigned count=reload_case<ARRAY_SIZE(attempts) && !iso_preflight_fault() ?
                                        attempts[reload_case] : 0;

                                    assert(reload_stores==count && reload_store_logs==count && reload_summary==1);
                                    assert(!reload_maps && reload_claims==(stores ? 2 : 0));
                                    assert(dma_frees==!stores && p.mac_clock_verified==stores);
                                    if (!enable_case)
                                        assert(!(mac_regs[0]&BIT(31)));
                                    assert(prep_summary==reload_prep() && prep_attempts==(prep_attempt_expected() && !iso_preflight_fault()) &&
                                           prep_logs==prep_attempts);
                                    if (reload_success() && !iso_preflight_fault())
                                        assert(reload_word_logs==6 && reload_rmbs==(reload_prep() ? 22 : 18) &&
                                               reload_wmbs==2 && (enable_case || mac_regs[0]==MAC_DISABLED_CTRL) &&
                                               mac_regs[1]==MAC_D51_BASE);
                                    if (!enable_case)
                                        reload_coverage|=1ULL<<reload_case;
                                    else if (iso_case) {
                                        assert(iso_summary==1 && enable_summary==1 && !iso_maps);
                                        assert(iso_claims==(stores ? ARRAY_SIZE(iso_addrs) : 0));
                                        assert(iso_reads==iso_results[iso_case].reads &&
                                               iso_words==iso_results[iso_case].words);
                                        assert(enable_stores==iso_results[iso_case].stores &&
                                               enable_store_logs==enable_stores);
                                        assert(enable_words==4*(enable_stores+!iso_preflight_fault()));
                                        assert(mac_regs[0]==(MAC_DISABLED_CTRL|
                                               ((enable_stores==1 || window_stores==1 ||
                                                 window_case==WIN_DISABLE_FAULT || window_case==REL_DISABLE_DROP) &&
                                                 window_case!=REL_ENABLE_DROP ? BIT(31) : 0)));
                                        if (iso_success())
                                            assert(enable_rmbs==6);
                                        if (window_case) {
                                            unsigned count=window_success() ||
                                                window_case>=WIN_UNSTABLE_CURSOR ? 2 :
                                                window_case>=WIN_POST_GRANT ? 1 : 0;
                                            unsigned analog=window_success() ? JOINT_STORES :
                                                window_case>=WIN_PRE_GRANT ? 20 : 0;

                                            if (sniffer_case) {
                                                unsigned edge=6;
                                                bool pre=false;

                                                if (sniffer_case>=SNIFF_DROP && sniffer_case<SNIFF_DESC) {
                                                    edge=(sniffer_case-SNIFF_DROP)%6+1;
                                                    pre=sniffer_case>=SNIFF_PRE_GRANT && sniffer_case<SNIFF_POST_TX;
                                                } else if (sniffer_case==SNIFF_DESC || sniffer_case==SNIFF_TIME) {
                                                    edge=sniffer_case==SNIFF_DESC ? 2 : 4;
                                                    pre=true;
                                                }
                                                count=edge<=3 ? 0 : 2;
                                                assert(sniffer_logs==edge && sniffer_stores==edge-pre);
                                                assert(sniffer_verified==edge-!window_success());
                                                assert(release_logs==count && release_stores==count &&
                                                       release_verified==count);
                                                assert(!(sniffer_coverage & (1ULL<<sniffer_case)));
                                                sniffer_coverage|=1ULL<<sniffer_case;
                                            } else if (release_case()) {
                                                unsigned i=window_case-REL_OK;

                                                count=release_results[i].ctrl;
                                                analog=release_results[i].analog;
                                                assert(release_logs==release_results[i].logs &&
                                                       release_stores==release_results[i].stores &&
                                                       release_verified==release_results[i].verified);
                                                if (p.rx_pbus.active)
                                                    assert(p.rx_pbus.status==release_results[i].journal);
                                            } else {
                                                assert(!release_logs && !release_stores && !release_verified);
                                            }
                                            assert(window_summary==1 && window_stores==count &&
                                                   window_logs==count && window_analog==analog);
                                            assert(!dma_frees && iso_claims==ARRAY_SIZE(iso_addrs));
                                            if (!sniffer_case) {
                                                assert(!sniffer_logs && !sniffer_stores && !sniffer_verified);
                                                assert(!(window_coverage & (1ULL<<window_case)));
                                                window_coverage|=1ULL<<window_case;
                                            }
                                        }
                                        iso_coverage|=1ULL<<iso_case;
                                    } else {
                                        assert(enable_summary==1 && !dma_frees && mac_claims==3 &&
                                               state_claims==6 && reload_claims==2);
                                        assert(enable_stores==enable_results[enable_case].stores &&
                                               enable_store_logs==enable_stores &&
                                               enable_words==enable_results[enable_case].words);
                                        if (enable_success())
                                            assert(mac_regs[0]==MAC_DISABLED_CTRL && enable_rmbs==6);
                                        enable_coverage|=1ULL<<enable_case;
                                    }
                                }
                                clock_coverage|=1ULL<<clock_case;
                                success=!state_preflight() && (base_case ? base_success() && (!joint_case || joint_success()) :
                                    clock_case==CLOCK_OK || clock_case==CLOCK_SURVEY);
                                if (reload_case)
                                    success=reload_success() && (iso_case ? iso_success() : !enable_case || enable_success());
                                if (window_case)
                                    success=success && window_success();
                            }
                        }
                        mac_coverage|=BIT(mac_case);
                        prepared=prepared && success;
                    }
                    assert(master_logs==prepared);
                    assert(rc==(prepared ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                    if (sar2_case) {
                        static const unsigned commands[] = { 0, 8, 4, 3, 5, 6, 2, 5 };

                        assert(sar2_logs==1 && sar2_commands==commands[sar2_case]);
                        if (sar2_success()) {
                            assert(sar2_selects==4 && ana[S31_ANA_CONF1/4]==0xf7ff &&
                                   ana[S31_ANA_CONF2/4]==0x2004);
                            assert(sar2_code==(sar2_case==SAR2_PROGRAM ? 0xa5 : 0xb7));
                            assert(sar2_init==(sar2_case==SAR2_PROGRAM ? 0x78 : 0x44));
                        } else {
                            assert(sar2_selects==(sar2_case==SAR2_XTAL_GRANT ||
                                                  sar2_case==SAR2_BAD_ROUTE ? 2 : 0));
                        }
                        assert(fe[0x1c/4]==(BIT(31)|BIT(18)) && !fe[0x28/4]);
                    } else {
                        assert(!sar2_logs && !sar2_commands && !sar2_selects);
                    }
                    if (post_case==POST_OK)
                        assert(post_ram[20]==(0x0f62u | ((u32)rfpll_final<<16)) && post_fe[0]==0x88ffff21 &&
                               post_fe[1]==0xa6001200);
                    assert(s31_icg_bench_fault && r.session.lease.phase==S31_CAL_QUARANTINED);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                    assert(writes==stopped && post_logs==1);
                    assert(rx_logs==(rx_case && rx_case!=RX_SAR2_FAIL));
                    continue;
                }
                assert(!post_writes && !post_reads && !post_fe_writes && !post_logs);
                if (freq_case>=CAP_TSENS_FF) {
                    assert(rc==-EIO && !rc_logs && !rfpll_logs && !freq_logs && !freq_commands);
                    assert(!cap_logs && !master_logs && s31_icg_bench_fault);
                    assert(r.session.lease.phase==S31_CAL_QUARANTINED);
                    continue;
                }
                assert(cap_logs==(freq_case==CAP_HIGH || freq_case==CAP_LOW));
                if (freq_case==FREQ_SHORT) {
                    assert(rc==-ESTALE && !rfpll_logs && !freq_logs && !freq_commands);
                    assert(!p.worker_master_stores && r.session.lease.phase==S31_CAL_PREPARED);
                    continue;
                }
                assert(rc==(freq_success() ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                assert(rfpll_logs==1 && master_logs==freq_success());
                assert(freq_logs==(freq_case!=FREQ_CHGP_FAIL));
                switch (freq_case) {
                case FREQ_ANA_CLEAR:
                case FREQ_PAIRED:
                case FREQ_EDGE:
                case FREQ_STALE_DONE:
                case FREQ_SAMPLED_EDGE:
                    assert(freq_commands==programmed+2*freq_polls-1+ARRAY_SIZE(freq_final));
                    assert(freq_polls==(freq_case==FREQ_SAMPLED_EDGE ? 2u : 1u));
                    assert(freq_selects==12);
                    assert(freq_rf[2]==0xff && freq_rf[11]==0x04 && freq_rf[0]==0x68);
                    assert(freq_sdm[0]==0xa8 && freq_sdm[6]==0xe5);
                    break;
                case CAP_HIGH:
                case CAP_LOW:
                    assert(freq_commands==programmed+1+ARRAY_SIZE(freq_final)+
                           (freq_case==CAP_HIGH ? 4 : 6));
                    assert(freq_rf[1]==0x99 && freq_rf[2]==(freq_case==CAP_HIGH ? 0xff : 0xbf));
                    assert(freq_selects==12);
                    break;
                case CAP_BAD_READ:
                case CAP_GRANT:
                case CAP_DEADLINE:
                    assert(freq_commands==programmed+1+ARRAY_SIZE(freq_final)+3);
                    assert(freq_rf[2]==0xff);
                    assert(freq_selects==(freq_case==CAP_BAD_READ ? 12 : 10));
                    break;
                case FREQ_TIMEOUT:
                    assert(freq_polls==32 && freq_commands==programmed+63);
                    break;
                case FREQ_PHASE_LATE:
                    assert(freq_polls==1 && freq_commands==programmed+1);
                    break;
                case FREQ_STALE_BUS:
                    assert(!freq_polls && freq_commands==programmed+1);
                    break;
                case FREQ_FINAL_SDM:
                    assert(freq_polls==1 && freq_commands==programmed+2);
                    break;
                case FREQ_READBACK:
                    assert(freq_commands==3);
                    break;
                case FREQ_ANA_BEFORE:
                    assert(freq_commands==FREQ_CLEAR_INDEX && freq_ana_fault_logs==1);
                    break;
                case FREQ_ANA_SKIPPED:
                    assert(freq_commands==FREQ_CLEAR_INDEX && !freq_ana_fault_logs);
                    break;
                case FREQ_ANA_OTHER_BIT:
                case FREQ_ANA_LOW24:
                case FREQ_ANA_SPLIT:
                    assert(freq_commands==FREQ_CLEAR_INDEX+1 && freq_ana_fault_logs==1);
                    break;
                case FREQ_ANA_BAD_ECHO:
                case FREQ_ANA_RESOURCE_LOSS:
                    assert(freq_commands==FREQ_CLEAR_INDEX+1 && !freq_ana_fault_logs);
                    break;
                case FREQ_ANA_LATE:
                case FREQ_ANA_WRONG_BYTE:
                case FREQ_ANA_STALE_BYTE:
                    assert(freq_commands==FREQ_CLEAR_INDEX+2);
                    assert(freq_ana_fault_logs==(freq_case!=FREQ_ANA_STALE_BYTE));
                    break;
                case FREQ_ANA_REASSERT:
                    assert(freq_commands==FREQ_CLEAR_INDEX+5 && freq_ana_fault_logs==1);
                    break;
                case FREQ_SET_SKIPPED:
                case FREQ_SET_WRONG_WRITE:
                case FREQ_SET_EARLY:
                    assert(freq_commands==FREQ_SET_INDEX && freq_edge_logs==1);
                    break;
                case FREQ_HIGH_CLEARS:
                case FREQ_SET_STALE_WRITE:
                case FREQ_SET_BAD_ECHO:
                case FREQ_SET_RESOURCE_LOSS:
                case FREQ_SET_LEASE_LOSS:
                case FREQ_SET_OTHER_BIT:
                case FREQ_SET_LOW24:
                case FREQ_SET_SPLIT:
                case FREQ_SET_ROUTE:
                case FREQ_SET_SELECTOR:
                case FREQ_SET_SIBLING:
                    assert(freq_commands==FREQ_SET_INDEX+1 && freq_edge_logs==1);
                    break;
                case FREQ_SET_WRONG_BYTE:
                case FREQ_SET_STALE_BYTE:
                case FREQ_SET_CHATTER:
                case FREQ_SET_LATE:
                case FREQ_SET_READ_ECHO:
                case FREQ_SET_READ_LEASE:
                    assert(freq_commands==programmed && freq_edge_logs==1);
                    break;
                case FREQ_SET_OFF_STAGE:
                    assert(freq_commands==programmed && freq_edge_logs==2);
                    break;
                case FREQ_FINAL_RESERVE:
                    assert(freq_polls==1 && freq_commands==programmed+1 && freq_selects==8);
                    break;
                case FREQ_ROUTE:
                case FREQ_BUSY_LATE:
                    assert(freq_commands==1);
                    break;
                default:
                    assert(!freq_commands && !freq_selects);
                    break;
                }
                assert(s31_icg_bench_fault && r.session.lease.phase==S31_CAL_QUARANTINED);
                if ((freq_case>FREQ_ANA_CLEAR && freq_case<FREQ_PAIRED) ||
                    (freq_case>FREQ_PAIRED && freq_case<FREQ_FINAL_RESERVE))
                    assert(freq_refusal_writes && writes==freq_refusal_writes &&
                           freq_selects==6 && !freq_polls);
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
                continue;
            }
            if (rfpll) {
                bool success=rfpll_case<=RFPLL_LAST;
                unsigned stopped=writes;
                unsigned commands=rfpll_expected;

                if (rfpll_case==RFPLL_SHORT) {
                    assert(rc==-ESTALE && !filter_commands && !rc_logs && !master_logs);
                    assert(!rfpll_commands && !rfpll_logs && !p.worker_master_stores);
                    assert(!s31_icg_bench_fault && r.session.lease.phase==S31_CAL_PREPARED);
                    continue;
                }
                if (rfpll_case==RFPLL_ENDPOINT || rfpll_case==RFPLL_FILTER_FAIL)
                    commands=0;
                else if ((rfpll_case>=RFPLL_ROUTE_DRIFT && rfpll_case<=RFPLL_CMD_LATE) ||
                         rfpll_case==RFPLL_ANA_DRIFT)
                    commands=1;
                else if (rfpll_case==RFPLL_INIT_READBACK)
                    commands=3;
                else if (rfpll_case==RFPLL_STALE || rfpll_case==RFPLL_PHASE_LATE)
                    commands=rfpll_poll_start+(rfpll_case==RFPLL_STALE);
                assert(rc==(success ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                assert(master_logs==success && rfpll_commands==commands);
                assert(filter_logs==(rfpll_case!=RFPLL_FILTER_FAIL));
                assert(rfpll_logs==filter_logs);
                if (success)
                    assert(rfpll_bank[15]==rfpll_final && rfpll_observed==rfpll_polls &&
                           ana[S31_ANA_CONF1/4]==0xf7ff && ana[S31_ANA_CONF2/4]==0x2004 &&
                           ana[0]==0x002f0669 && model_tsens_clk==BIT(30) &&
                           (measure_ctrl&BIT(22)));
                if (rfpll_case==RFPLL_TIMEOUT)
                    assert(rfpll_observed==32 && (rfpll_bank[15]&0x60)==0x20);
                assert(s31_icg_bench_fault && r.session.lease.phase==S31_CAL_QUARANTINED);
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
                continue;
            }
            if (filter) {
                bool success=filter_case<=FILTER_MIXED;
                unsigned stopped=writes;
                unsigned commands=success || filter_case==FILTER_RESTORE ? filter_expected_count :
                    filter_case==FILTER_READBACK ? 3 : filter_case==FILTER_ECHO ? 2 :
                    filter_case>=FILTER_STALE && filter_case<=FILTER_TSENS;

                if (filter_case==FILTER_SHORT) {
                    assert(rc==-ESTALE && !filter_commands && !rc_logs && !master_logs);
                    assert(!p.worker_master_stores && !s31_icg_bench_fault &&
                           r.session.lease.phase==S31_CAL_PREPARED);
                    continue;
                }
                assert(rc==(success ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                assert(filter_commands==commands && filter_logs==success && master_logs==success);
                assert(rc_logs==(filter_case!=FILTER_INCONCLUSIVE));
                assert(s31_icg_bench_fault && r.session.lease.phase==S31_CAL_QUARANTINED);
                if (success)
                    assert(ana[S31_ANA_CONF1/4]==0xf7ff && model_tsens_clk==BIT(30) &&
                           (measure_ctrl&BIT(22)) && rc_gate==0xa1 && rc_regs[19]==0xe6);
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
                continue;
            }
            if (rc_case) {
                bool success=rc_case==RC_OK || rc_case==RC_PRESET;
                unsigned stopped=writes;
                unsigned commands=rc_case==RC_OK ? 28 : rc_case==RC_PRESET ? 20 :
                                  rc_case==RC_ECHO ? 2 : rc_case==RC_READBACK ? 3 :
                                  rc_case>=RC_STALE && rc_case<RC_LEASE_SHORT;

                if (rc_case==RC_LEASE_SHORT) {
                    assert(rc==-ESTALE && !rc_commands && !rc_logs && !master_logs);
                    assert(!p.worker_master_stores && !s31_icg_bench_fault && r.session.lease.phase==S31_CAL_PREPARED);
                    continue;
                }
                assert(rc==(success ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                fprintf(stderr,"RC case=%u rc=%ld count=%u expected=%u log=%u master=%u\n",rc_case,rc,rc_commands,commands,rc_logs,master_logs);
                assert(rc_commands==commands && rc_logs==success && master_logs==success);
                assert(s31_icg_bench_fault && r.session.lease.phase==S31_CAL_QUARANTINED);
                if (success)
                    assert(rc_waited && rc_gate==0xa1 && rc_regs[19]==0xe6 &&
                           rc_regs[15]==0x0f && rc_regs[17]==0xf5);
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
                continue;
            }
            if (measure_case) {
                bool success=measure_case<MEASURE_HART;
                unsigned stopped=writes;
                unsigned attempts=measure_case==MEASURE_MASK_CLEAR ? 5 : 6;

                if (measure_case==MEASURE_HART)
                    attempts=0;
                if (measure_case==MEASURE_LATCH)
                    attempts=3;
                if (measure_case==MEASURE_POWERED || measure_case==MEASURE_READ_DRIFT ||
                    measure_case==MEASURE_WAKE_ACTIVE || measure_case==MEASURE_SAMPLE_ACTIVE ||
                    measure_case==MEASURE_LEASE)
                    attempts=4;
                if (measure_case>=MEASURE_DROP && measure_case<MEASURE_PRE_READ)
                    attempts=1+(measure_case-MEASURE_DROP)%6;
                if (success) {
                    unsigned bank_reads=MEASURE_BANK_READS;

                    if (measure_case==MEASURE_MASK_CLEAR)
                        bank_reads-=5;
                    assert(measure_samples==8 && measure_sleeps==8 && measure_bank_reads==bank_reads);
                }
                if (measure_case>=MEASURE_BANK_GRANT) {
                    unsigned read=measure_case-MEASURE_BANK_GRANT;

                    attempts=read<2 ? 3 : read<12 ? 4 : read<17 ? 5 : 6;
                    assert(grant_lost && measure_bank_reads>read);
                }
                if (measure_case>=MEASURE_PRE_READ && measure_case<MEASURE_POST_READ)
                    assert(measure_samples==measure_case-MEASURE_PRE_READ);
                if (measure_case>=MEASURE_POST_READ && measure_case<MEASURE_BANK_GRANT)
                    assert(measure_samples==measure_case-MEASURE_POST_READ+1);
                assert(rc==(success ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                assert(measure_stores==attempts && measure_logs==success);
                assert(master_logs==success && tsens_logs==1 && s31_icg_bench_fault);
                assert(tsens_setup==2 && tsens_commands==1 && tsens_data==0x2f);
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
                continue;
            }
            if (tsens_case) {
                bool success=tsens_case==TSENS_OK || tsens_case==TSENS_NOOP;
                unsigned expected_commands=3, stopped=writes;
                if (tsens_case==TSENS_NOOP || tsens_case>=TSENS_PHASE)
                    expected_commands=1;
                if (tsens_case>=TSENS_DROP && tsens_case<TSENS_PHASE)
                    expected_commands=1+(tsens_case-TSENS_DROP)%3;
                if (tsens_case==TSENS_WRONG_WRITE)
                    expected_commands=2;
                if (tsens_case>=TSENS_BASELINE && tsens_case<=TSENS_ROUTE)
                    expected_commands=0;
                assert(rc==(success ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                assert(tsens_setup==(tsens_case==TSENS_BASELINE ? 0 :
                                     tsens_case==TSENS_SELECTOR ? 1 : 2));
                assert(tsens_commands==expected_commands && tsens_logs==success);
                assert(master_stores==2 && partial_stores==13 && analog_reads==2);
                assert(analog_logs==(tsens_case!=TSENS_BASELINE));
                assert(master_logs==success && s31_icg_bench_fault && !model_tsens_clk);
                assert(slave_writes==2 && rf_stores==1 && adc_stores==2);
                if (success)
                    assert(tsens_data==0xaf && ana[0]==0x00af0669);
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
                continue;
            }
            if (partial_case) {
                bool success=partial_case==PARTIAL_OK && (!analog_case || analog_case==ANALOG_OK);
                unsigned stopped=writes, attempts=0;

                if (partial_case==PARTIAL_OK)
                    attempts=13;
                else if (partial_case>=PARTIAL_SECOND)
                    attempts=(partial_case-PARTIAL_SECOND)%14;
                else if (partial_case>=PARTIAL_ECHO)
                    attempts=1+partial_case-PARTIAL_ECHO;
                assert(rc==(success ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                assert(partial_stores==attempts && p.worker_pwdet_fe_stores==attempts);
                assert(master_stores==2 && master_logs==success && partial_logs==success);
                if (analog_case) {
                    unsigned samples=analog_case==ANALOG_NO_MAP ? 0 :
                        analog_case<=ANALOG_AON_DRIFT ? 2 : 1;

                    assert(analog_reads==samples && analog_logs==success);
                }
                assert(s31_icg_bench_fault && !inventory_logs && !adc_logs && !powered_logs);
                if (success) {
                    static const u32 endpoint[]={
                        0x00284508,0x0f0f0fff,0x00ff0f64,0xaaaa,0xa0000000,7,0,0,
                        0,0x16100003,0x26240c04,0x00100000,
                    };
                    assert(partial_passes==28);
                    for (unsigned i=0;i<ARRAY_SIZE(endpoint);i++)
                        assert(fe[inventory_offsets[i]/4]==endpoint[i]);
                }
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped && slave_writes==2 && rf_stores==1 && adc_stores==2);
                continue;
            }
            if (p.worker_master_trial) {
                unsigned stopped=writes, attempts=2;
                if (master_case>=MASTER_LATCH && master_case<=MASTER_TXRX)
                    attempts=0;
                if (master_case==MASTER_FIRST_READ || master_case==MASTER_FIRST_SECOND_READ ||
                    master_case==MASTER_GRANT_FIRST || master_case==MASTER_TIME_FIRST ||
                    master_case==MASTER_ADC_FIRST)
                    attempts=1;
                bool success=master_case==MASTER_OK && inventory_case<=INVENTORY_OK;
                unsigned passes=inventory_case==INVENTORY_OFF ||
                                (inventory_case>=INVENTORY_ENTRY_GRANT &&
                                 inventory_case<=INVENTORY_ENTRY_TXRX) ? 0 :
                                inventory_case>=INVENTORY_MID_GRANT &&
                                inventory_case<=INVENTORY_MID_DEADLINE ? 1 : 2;
                assert(rc==(success ? S31_PHY_WORKER_MASTER_TERMINAL : -EIO));
                assert(inventory_passes==passes && inventory_logs==(inventory_case==INVENTORY_OK));
                assert(master_stores==attempts && p.worker_master_stores==attempts);
                assert(master_logs==success && !adc_logs && !powered_logs);
                assert(adc_stores==2 && rf_stores==1 && slave_writes==2);
                assert(s31_icg_bench_fault && p.worker_adc_digital_pending);
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
                continue;
            }
            if (p.worker_adc_digital) {
                unsigned stopped=writes;
                assert(powered_step==6);
                if (adc_case==ADC_OK || adc_case==ADC_MASK) {
                    assert(rc==(adc_case==ADC_OK?S31_PHY_WORKER_RF_PWR_READY:-ENODATA));
                    assert(adc_stores==(adc_case==ADC_OK?4:0));
                    assert(adc_reads==(adc_case==ADC_OK?12:0));
                    assert(adc_logs==(adc_case==ADC_OK?1:0));
                    assert(!p.worker_adc_digital_pending && !p.worker_powered_reg4_pending);
                    assert(!s31_icg_bench_fault && rf_stores==2 && reg4_logs==1 && powered_logs==1);
                    assert(fe[0x448/4]==adc_words[0] && slave_writes==4);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                } else {
                    unsigned attempted=adc_case==ADC_BASELINE?0:4;
                    if (adc_case>=ADC_PRE_GRANT)
                        attempted=(adc_case-ADC_PRE_GRANT)%4;
                    else if (adc_case>=ADC_DROP)
                        attempted=1+(adc_case-ADC_DROP)%4;
                    assert(rc==-EIO && adc_stores==attempted && !adc_logs && !powered_logs);
                    assert(s31_icg_bench_fault && p.worker_adc_digital_pending==(attempted!=0));
                    assert(rf_stores==((adc_case==ADC_FINAL_HEALTH || adc_case==ADC_FINAL_READ)?2:1));
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                    now=r.deadline_ms;
                    s31_runtime_expiry_work(&p.expiry);
                }
                assert(writes==stopped);
                continue;
            }
            if (p.worker_powered_reg4) {
                unsigned stopped=writes;
                if (powered_case==POWERED_SHORT_LEASE) {
                    assert(rc==-ESTALE && !rf_stores && !ana_writes && !powered_step);
                    continue;
                }
                if (powered_case==POWERED_OK || powered_case==POWERED_CHANGED) {
                    assert(rc==S31_PHY_WORKER_RF_PWR_READY && powered_step==6);
                    assert(powered_logs==1 && reg4_logs==1 && !p.worker_powered_reg4_pending);
                    assert(p.bbpll_compare_latch[0]==final_varied_results[3]);
                    assert(p.bbpll_compare_latch[1]==final_varied_results[1]);
                    assert(ana[0]==p.bbpll_compare_latch[0] && ana[1]==p.bbpll_compare_latch[1]);
                    assert(ana[0x0c/4]==0x06000000 && slave_writes==4);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                } else if (powered_case==POWERED_NO_SW || powered_case==POWERED_SHORT_PHASE) {
                    assert(rc==-ENODATA && !powered_step && !powered_logs && !reg4_logs);
                    assert(rf_stores==2 && !s31_icg_bench_fault && !p.worker_powered_reg4_pending);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                } else {
                    unsigned expected_step=0;
                    if (powered_case>=POWERED_TIMING)
                        expected_step=1+(powered_case-POWERED_TIMING)%6;
                    else if (powered_case>=POWERED_DROP)
                        expected_step=1+powered_case-POWERED_DROP+
                                      (powered_case>=POWERED_DROP+2?2:0);
                    else if (powered_case>=POWERED_BUSY)
                        expected_step=3+(powered_case-POWERED_BUSY)%2;
                    else if (powered_case==POWERED_INCONSISTENT)
                        expected_step=4;
                    else if (powered_case>=POWERED_FINAL_HEALTH)
                        expected_step=6;
                    assert(rc==-EIO && powered_step==expected_step && !powered_logs && !reg4_logs);
                    assert(s31_icg_bench_fault && p.worker_bias_m0_store_pending);
                    assert(p.worker_powered_reg4_pending==(expected_step!=0));
                    assert(!memcmp(p.held_ana,held_before,sizeof(held_before)));
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                    now=r.deadline_ms;
                    s31_runtime_expiry_work(&p.expiry);
                }
                assert(writes==stopped);
                continue;
            }
            if (p.worker_bbpll_reg4 && reg4_case!=REG4_NO_TIMING) {
                unsigned stopped=writes;
                if (reg4_case==REG4_SHORT_LEASE) {
                    assert(rc==-ESTALE && !rf_stores && !ana_writes && !reg4_reads);
                    continue;
                }
                if (reg4_case==REG4_SHORT_GROUP) {
                    assert(rc==-ENODATA && !pbus_stores && !sw_stores && !reg4_reads &&
                           !reg4_logs && rf_stores==2 && final_step==FINAL_OPS);
                    assert(!s31_icg_bench_fault && !p.worker_bias_m0_store_pending);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY && writes==stopped);
                    continue;
                }
                assert(sw_stores==8 && group_logs==1 && rf_stores==2);
                if (reg4_case==REG4_OK || reg4_case==REG4_EXTENDED ||
                    reg4_case==REG4_STATUS_CHANGED || reg4_case==REG4_STATUS_VARIATION) {
                    assert(rc==S31_PHY_WORKER_RF_PWR_READY && reg4_reads==2 && reg4_logs==1);
                    u32 last0=final_case==FINAL_VARIATION?final_varied_results[3]:final_result;
                    u32 last1=final_case==FINAL_VARIATION?final_varied_results[1]:final_result;
                    assert(p.bbpll_compare_latch[0]==last0 && p.bbpll_compare_latch[1]==last1);
                    held_before[S31_ANA_OBS_CTRL0]=last0;
                    held_before[S31_ANA_OBS_CTRL1]=last1;
                    assert(!memcmp(p.held_ana,held_before,sizeof(held_before)));
                    assert(!s31_icg_bench_fault && !p.worker_bias_m0_store_pending);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                } else {
                    unsigned expected_reads=reg4_case==REG4_PRECHECK?0:
                        reg4_case<REG4_ECHO?2:1+(reg4_case-REG4_ECHO)%2;
                    unsigned expected_step=reg4_case==REG4_RESTORE?11:
                        (reg4_case==REG4_HEALTH || reg4_case==REG4_LATCH)?8:7;
                    assert(rc==-EIO && reg4_reads==expected_reads && final_step==expected_step);
                    assert(p.bbpll_route_attempted && p.worker_bias_m0_store_pending);
                    assert(!reg4_logs && !final_success_logs && s31_icg_bench_fault);
                    assert(!memcmp(p.held_ana,held_before,sizeof(held_before)));
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                    now=r.deadline_ms;
                    s31_runtime_expiry_work(&p.expiry);
                }
                assert(writes==stopped);
                continue;
            }
            if (p.worker_sw_timing) {
                unsigned stopped=writes;
                if (sw_case==SW_OK || sw_case==SW_SHORT) {
                    assert(rc==(sw_case==SW_OK?S31_PHY_WORKER_RF_PWR_READY:-ENODATA));
                    assert(sw_stores==(sw_case==SW_OK?8:0));
                    assert(!reg4_reads && !reg4_logs);
                    assert(group_logs==1 && pbus_stores==21 && rf_stores==2);
                    assert(ana[0x24/4]==0x42 && ana[0x28/4]==0x42 && ana[0x2c/4]==0x42);
                    assert(!p.worker_sw_timing_pending && !s31_icg_bench_fault);
                    assert(final_step==FINAL_OPS && slave[0]==0x77 && slave[1]==0x77);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                } else {
                    unsigned count=sw_case==SW_PRECHECK?0:1+(sw_case-SW_DROP)%8;
                    assert(rc==-EIO && sw_stores==count);
                    assert(p.worker_sw_timing_pending==(count!=0));
                    assert(rf_stores==1 && !final_step && s31_icg_bench_fault);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                    now=r.deadline_ms;
                    s31_runtime_expiry_work(&p.expiry);
                }
                assert(writes==stopped);
                continue;
            }
            if (p.worker_pbus_group) {
                unsigned stopped=writes;
                assert(group_logs==(group_case==GROUP_OK));
                if (group_case==GROUP_INITIAL_SHORT) {
                    assert(rc==-ESTALE && !pbus_stores && !rf_stores && !ana_writes);
                    assert(!p.worker_pbus_pending && !s31_icg_bench_fault);
                } else if (group_case<=GROUP_PRESTORE_SHORT || group_case==GROUP_DEADLINE) {
                    bool success=group_case==GROUP_OK;
                    assert(rc==(success?S31_PHY_WORKER_RF_PWR_READY:-ENODATA));
                    assert(pbus_stores==(success?21:0) && !p.worker_pbus_pending && !p.worker_pbus_debug);
                    assert(rf_stores==2 && final_step==FINAL_OPS && slave[0]==0x77 && slave[1]==0x77);
                    assert(!s31_icg_bench_fault && w.bias_vendor_seen && !p.worker_bias_m0_store_pending);
                    assert(fe[0x884/4]==0x5ffa0000 && fe[0x890/4]==0x00800a50);
                    for (unsigned i=0;i<ARRAY_SIZE(pbus_offsets);i++)
                        assert(fe[pbus_offsets[i]/4]==(i<7?pbus_words[i]:0));
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                } else {
                    unsigned count=1;
                    if (group_case>=GROUP_DEADLINE)
                        count=group_case-GROUP_DEADLINE;
                    else if (group_case>=GROUP_GRANT)
                        count=group_case-GROUP_GRANT;
                    else if (group_case>=GROUP_DROP)
                        count=group_case-GROUP_DROP+1;
                    else if (group_case>=GROUP_SIBLING)
                        count=3+2*(group_case-GROUP_SIBLING);
                    else if (group_case>=GROUP_WRONG)
                        count=4+2*(group_case-GROUP_WRONG);
                    else if (group_case>=GROUP_BUSY)
                        count=3+2*(group_case-GROUP_BUSY);
                    assert(rc==-EIO && pbus_stores==count && p.worker_pbus_pending==(count!=0));
                    assert(rf_stores==1 && !final_step && p.worker_bias_m0_store_pending &&
                           s31_icg_bench_fault && !w.bias_vendor_seen);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                    now=r.deadline_ms;
                    s31_runtime_expiry_work(&p.expiry);
                }
                assert(writes==stopped);
                continue;
            }
            if (p.worker_pbus_inverse) {
                unsigned stopped=writes;
                if (pbus_case==PBUS_SHORT_LEASE) {
                    assert(rc==-ESTALE && !pbus_stores && !rf_stores && !ana_writes);
                    assert(!p.worker_pbus_pending && !s31_icg_bench_fault);
                } else if (pbus_case<=PBUS_PREFLIGHT || pbus_case==PBUS_STORE_DEADLINE) {
                    bool restored=pbus_case<PBUS_PREFLIGHT;
                    assert(rc==(restored?S31_PHY_WORKER_RF_PWR_READY:-ENODATA));
                    assert(pbus_stores==(restored?9:0) && !p.worker_pbus_pending && !p.worker_pbus_debug);
                    assert(rf_stores==2 && final_step==FINAL_OPS && slave[0]==0x77 && slave[1]==0x77);
                    assert(!s31_icg_bench_fault && w.bias_vendor_seen && !p.worker_bias_m0_store_pending);
                    assert(fe[0x884/4]==0x5ffa0000 && fe[0x890/4]==0x00800a50 &&
                           fe[0x88c/4]==0x3ff87fff && !fe[0x898/4]);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                } else {
                    unsigned count=1;
                    if (pbus_case>=PBUS_STORE_DEADLINE)
                        count=pbus_case-PBUS_STORE_DEADLINE;
                    else if (pbus_case>=PBUS_STORE_GRANT)
                        count=pbus_case-PBUS_STORE_GRANT;
                    else if (pbus_case>=PBUS_DROP)
                        count=pbus_case-PBUS_DROP+1;
                    else if (pbus_case==PBUS_BUSY_SET || pbus_case==PBUS_POLL_GRANT ||
                             pbus_case==PBUS_POLL_DEADLINE)
                        count=3;
                    else if (pbus_case==PBUS_WRONG_SET)
                        count=4;
                    else if (pbus_case==PBUS_BUSY_INVERSE)
                        count=5;
                    else if (pbus_case==PBUS_WRONG_INVERSE)
                        count=6;
                    assert(rc==-EIO && pbus_stores==count && p.worker_pbus_pending==(count!=0));
                    assert(rf_stores==1 && !final_step && p.worker_bias_m0_store_pending &&
                           s31_icg_bench_fault && !w.bias_vendor_seen);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                    now=r.deadline_ms;
                    s31_runtime_expiry_work(&p.expiry);
                }
                assert(writes==stopped);
                continue;
            }
            if (observation_case==OBS_ADMISSION) {
                assert(rc==-ESTALE && !ana_writes && !rf_stores && !observation_reads);
                assert(!s31_icg_bench_fault && !p.worker_bias_m0_store_pending);
                continue;
            }
            if (observation_case) {
                assert(observation_reads==(observation_case==OBS_BAD_SDM ? 0 : 6));
                assert(pbus_reads==(p.worker_pbus_read?24:0));
                assert(pbus_logs==(observation_case==OBS_PBUS_OK?1:0));
                if ((observation_case>=OBS_WINDOW && observation_case<=OBS_INVERSE) ||
                    observation_case==OBS_PBUS_GRANT) {
                    assert(rc==-EIO && s31_icg_bench_fault && !w.bias_vendor_seen);
                    assert(p.worker_bias_m0_store_pending && p.worker_bias_bit1_attempted);
                    assert(rf_stores==((observation_case==OBS_OFF || observation_case==OBS_INVERSE) ? 2 : 1));
                    unsigned stopped=writes;
                    now=r.deadline_ms;
                    s31_runtime_expiry_work(&p.expiry);
                    assert(writes==stopped);
                } else {
                    assert(rc==((observation_case==OBS_IDLE || observation_case==OBS_PBUS_OK) ? S31_PHY_WORKER_RF_PWR_READY : -ENODATA));
                    assert(!s31_icg_bench_fault && w.bias_vendor_seen && rf_stores==2);
                    assert(!p.worker_rf_status_active && !p.worker_bias_m0_store_pending &&
                           !p.worker_bias_bit1_attempted && !p.bbpll_route_attempted);
                    assert(ana_commands==24 && slave_writes==4 && final_step==FINAL_OPS);
                    assert(slave[0]==0x77 && slave[1]==0x77 && !pmu[0x184/4]);
                    assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                }
                continue;
            }
            assert(!observation_reads && !pbus_reads && !pbus_logs);
            if (final_case==FINAL_SHORT_LEASE) {
                assert(rc==-ESTALE && !ana_writes && !rf_stores && !final_step);
            } else if (n>=RF_FINAL_CASES && final_case>=FINAL_WINDOW) {
                unsigned stopped=final_case==FINAL_WINDOW?FINAL_OPS:
                    final_case==FINAL_LATE_COMPLETION?3:
                    final_case<FINAL_COMMAND_CASES?(final_case-FINAL_FIXED_CASES)%FINAL_OPS+1:
                    final_command_steps[(final_case-FINAL_COMMAND_CASES)%FINAL_COMMANDS]+1;
                assert(rc==-EIO && s31_icg_bench_fault && !w.bias_vendor_seen);
                assert(!final_success_logs && strstr(final_diagnostic,"failed="));
                if (final_case==FINAL_WINDOW)
                    assert(strstr(final_diagnostic,"stage=route-restore master=0 failed=final-deadline"));
                if (final_case==FINAL_LATE_COMPLETION)
                    assert(strstr(final_diagnostic,"stage=busy-poll failed=busy-deadline") &&
                           strstr(final_diagnostic,"sampled=1"));
                for (unsigned cmd=0;cmd<FINAL_COMMANDS;cmd++) {
                    if (stopped!=final_command_steps[cmd]+1)
                        continue;
                    unsigned offset=final_case-FINAL_FIXED_CASES;
                    if (final_case>=FINAL_FIXED_CASES && final_case<FINAL_COMMAND_CASES) {
                        unsigned fault=offset/FINAL_OPS;
                        if (fault==FINAL_GRANT) {
                            assert(strstr(final_diagnostic,"stage=busy-poll failed=live-lease"));
                            assert(strstr(final_diagnostic,"sampled=0"));
                        }
                        if (fault==FINAL_EXPIRY)
                            assert(strstr(final_diagnostic,"stage=busy-poll failed=session-deadline"));
                        if (fault==FINAL_POWER)
                            assert(strstr(final_diagnostic,"stage=busy-poll failed=rf-power"));
                    }
                    if (final_case>=FINAL_COMMAND_CASES) {
                        unsigned fault=(final_case-FINAL_COMMAND_CASES)/FINAL_COMMANDS;
                        if (fault==FINAL_BUSY) {
                            assert(strstr(final_diagnostic,"stage=busy-poll failed=busy-deadline"));
                            assert(strstr(final_diagnostic,"sampled=1"));
                            assert(strstr(final_diagnostic,"pre/poll/post_us=0/10000/0"));
                        }
                        if (fault==FINAL_WR || fault==FINAL_RESERVED)
                            assert(strstr(final_diagnostic,"stage=postcheck failed=command-echo"));
                        if (fault>=FINAL_UDF)
                            assert(strstr(final_diagnostic,"stage=result failed=unhealthy-status"));
                    }
                }
                assert(final_step==stopped && p.bbpll_route_attempted==(stopped>=6));
                assert(p.worker_bias_m0_store_pending && p.worker_bias_bit1_attempted);
                assert(!memcmp(p.held_ana,held_before,sizeof(held_before)));
                assert(p.bbpll_compare_latch[0]==held_before[S31_ANA_OBS_CTRL0]);
                assert(p.bbpll_compare_latch[1]==held_before[S31_ANA_OBS_CTRL1]);
                unsigned stopped_writes=writes;
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped_writes);
            } else if (rf_fault==RF_BASELINE || rf_fault==RF_NO_BB_I2C) {
                assert(rc==-EOPNOTSUPP && !s31_icg_bench_fault);
                assert(!ana_writes && !rf_stores && !p.worker_bias_m0_store_pending);
            } else if (rf_fault==RF_HP_POWER || rf_fault==RF_PERI) {
                assert(rc==-EIO && s31_icg_bench_fault);
                assert(!ana_writes && !rf_stores);
            } else if (rf_fault==RF_OK || rf_fault==RF_BAD_SDM || rf_fault==RF_STATUS_TRANSITION || rf_fault==RF_TIMING_OFF || rf_fault==RF_TIMING_DELAYED) {
                assert(rc==(rf_fault==RF_BAD_SDM ? -ENODATA : S31_PHY_WORKER_RF_PWR_READY));
                assert(w.bias_vendor_seen && !s31_icg_bench_fault && rf_dwelled);
                assert(rf_stores==2 && rf_reads==2 && rf_selector_restored);
                assert(!pmu[0x184/4] && ana_commands==24 && final_step==FINAL_OPS && slave_writes==4);
                assert(!p.worker_rf_status_active && ana[0x18/4]==0x2100e408);
                assert(final_success_logs==5 && !final_diagnostic[0]);
                assert(slave[0]==0x77 && slave[1]==0x77);
                assert(!p.worker_bias_m0_store_pending && !p.worker_bias_bit1_attempted);
                assert(!p.bbpll_route_attempted);
                u32 last0=final_case==FINAL_VARIATION?final_varied_results[3]:final_result;
                u32 last1=final_case==FINAL_VARIATION?final_varied_results[1]:final_result;
                assert(p.bbpll_compare_latch[0]==last0 && p.bbpll_compare_latch[1]==last1);
                held_before[S31_ANA_OBS_CTRL0]=last0;
                held_before[S31_ANA_OBS_CTRL1]=last1;
                assert(!memcmp(p.held_ana,held_before,sizeof(held_before)));
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY);
                if (final_case==FINAL_VARIATION) {
                    now=r.deadline_ms;
                    s31_runtime_expiry_work(&p.expiry);
                    assert(!s31_icg_bench_fault && !p.worker_fe_stage && !p.worker_freq_stage);
                    assert(ana[0]==last0 && ana[1]==last1);
                }
            } else {
                assert(rc==-EIO && s31_icg_bench_fault && !w.bias_vendor_seen);
                assert(p.worker_bias_m0_store_pending && p.worker_bias_bit1_attempted);
                assert(ana_commands==(rf_fault==RF_INVERSE ? 19u : 14u));
                assert(slave_writes==(rf_fault==RF_INVERSE ? 3u : 2u));
                unsigned expected_stores=(rf_fault==RF_PAUSE_DRIFT || rf_fault==RF_STATUS_EARLY) ? 0 :
                    (rf_fault==RF_POWER_OFF || rf_fault==RF_BIAS_LATCH ||
                     rf_fault==RF_INVERSE || rf_fault==RF_STATUS_STICKY || rf_fault==RF_TIMING_OFF_OTHER ||
                     rf_fault==RF_TIMING_STUCK || rf_fault==RF_TIMING_LOST_GRANT) ? 2 : 1;
                assert(rf_stores==expected_stores);
                unsigned stopped=writes;
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
            }
            continue;
        }

        if(release==5){
            p.worker_bias_vendor=true;
            assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EINVAL && !ana_writes);
            assert(!call(S31_PHY_WORKER_BIAS_READ,NULL) && w.bias_read_seen);
            assert(ana_commands==5 && !slave_writes);
            assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-ENOTTY);
            assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-ENOTTY);
            assert(call(S31_PHY_WORKER_BIAS_CTRL,NULL)==-ENOTTY);
            model_vendor=model_trial=true;ana_writes=ana_commands=0;
            unsigned stop=0;
            static const unsigned bad_readback[]={1,6,12,19,22,25};
            if(n>=1 && n<=25){
                trial_fault_at=stop=n;bias_fault=BIAS_GRANT;
            }else if(n<=31 && n>=26){
                trial_fault_at=stop=bad_readback[n-26];bias_fault=BIAS_ECHO;
            }else if(n==32){
                now=r.deadline_ms-260;
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-ESTALE && !ana_writes);
                now=0;
            }
            if(stop){
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                assert(s31_icg_bench_fault && !w.bias_vendor_seen && ana_commands==stop);
                assert(slave_writes==(unsigned)(stop>=5)+(unsigned)(stop>=10)+
                       (unsigned)(stop>=15)+(unsigned)(stop>=20));
                assert(p.worker_bias_bit1_attempted==(stop>=5));
                assert(p.worker_bias_m0_store_pending==(stop>=5));
                assert(!memcmp(p.held_ana,reference,sizeof(reference)));
                unsigned stopped=writes;
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EIO);
                now=r.deadline_ms;s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
            }else{
                assert(!call(S31_PHY_WORKER_BIAS_VENDOR,NULL) && w.bias_vendor_seen);
                assert(ana_commands==25 && ana_writes==29 && slave_writes==4);
                assert(slave[0]==0x77 && slave[1]==0x77);
                assert(!p.worker_bias_m0_store_pending && !p.worker_bias_bit1_attempted);
                assert(!memcmp(p.held_ana,reference,sizeof(reference)));
                assert(call(S31_PHY_WORKER_BIAS_VENDOR,NULL)==-EALREADY && ana_writes==29);
            }
            continue;
        }

        if(release==4){
            p.worker_bias_m0_test=p.worker_bias_test=p.worker_bias_bit1=true;
            assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-EINVAL && !ana_writes);
            assert(call(S31_PHY_WORKER_BIAS_CTRL,NULL)==-ENOTTY && !ana_writes);
            assert(!call(S31_PHY_WORKER_BIAS_READ,NULL) && w.bias_read_seen);
            assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-EINVAL && ana_commands==5);
            model_trial=true;ana_writes=ana_commands=0;
            assert(!call(S31_PHY_WORKER_BIAS_TEST,NULL) && w.bias_test_seen);
            assert(slave_writes==2 && !p.worker_bias_m0_store_pending);
            model_bit1=true;ana_writes=ana_commands=slave_writes=0;
            unsigned stop=0;
            if(n>=1 && n<=15){
                trial_fault_at=stop=n;bias_fault=BIAS_GRANT;
            }else if(n==16){
                trial_fault_at=stop=5;bias_fault=BIAS_MASTER0_DRIFT;
            }else if(n==17){
                trial_fault_at=stop=10;bias_fault=BIAS_MASTER0_DRIFT;
            }else if(n==18){
                trial_fault_at=stop=15;bias_fault=BIAS_BBPLL;
            }else if(n==19){
                slave[1]=0x76;stop=3;
            }else if(n==20){
                now=r.deadline_ms-160;
                assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-ESTALE && !ana_writes);
                now=0;
            }else if(n==21){
                trial_fault_at=stop=5;bias_fault=BIAS_ECHO;
            }
            if(n && n!=20){
                assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-EIO);
                assert(s31_icg_bench_fault && !w.bias_bit1_seen && ana_commands==stop);
                assert(slave_writes==(unsigned)(stop>=5)+(unsigned)(stop>=10));
                assert(p.worker_bias_bit1_attempted==(stop>=5));
                assert(p.worker_bias_m0_store_pending==(stop>=5));
                assert(!memcmp(p.held_ana,reference,sizeof(reference)));
                unsigned stopped=writes;
                assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-EIO);
                now=r.deadline_ms;s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
            }else{
                assert(!call(S31_PHY_WORKER_BIAS_BIT1,NULL) && w.bias_bit1_seen);
                assert(ana_commands==15 && ana_writes==19 && slave_writes==2);
                assert(slave[0]==0x77 && slave[1]==0x77);
                assert(!p.worker_bias_m0_store_pending && !p.worker_bias_bit1_attempted);
                assert(!memcmp(p.held_ana,reference,sizeof(reference)));
                assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-EALREADY && ana_writes==19);
            }
            continue;
        }
        if(release==3){
            p.worker_bias_m0_test=p.worker_bias_test=true;
            assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EINVAL && !ana_writes);
            assert(!call(S31_PHY_WORKER_BIAS_READ,NULL) && w.bias_read_seen);
            assert(call(S31_PHY_WORKER_BIAS_BIT1,NULL)==-ENOTTY);
            assert(call(S31_PHY_WORKER_BIAS_CTRL,NULL)==-ENOTTY);
            assert(ana_writes==9 && ana_commands==5 && !slave_writes);

            model_trial=true;
            ana_writes=ana_commands=0;
            unsigned stop=0;
            if(n>=1 && n<=15){
                trial_fault_at=stop=n;
                bias_fault=BIAS_GRANT;
            }else if(n==16){
                master0_pre_store_at=1;
            }else if(n==17 || n==18 || n==19){
                trial_fault_at=stop=n==17?4:n==18?5:10;
                bias_fault=BIAS_MASTER0_DRIFT;
            }else if(n==20 || n==21){
                slave[n-20]=0x76;
                stop=n==20?1:3;
            }else if(n==22){
                trial_fault_at=stop=15;
                bias_fault=BIAS_BBPLL;
            }else if(n==23){
                trial_fault_at=stop=5;
                bias_fault=BIAS_MARGIN;
            }else if(n==24){
                trial_fault_at=stop=10;
                bias_fault=BIAS_BUSY;
            }else if(n==25){
                trial_fault_at=stop=6;
                bias_fault=BIAS_CLOCK;
            }else if(n==26){
                bias_fault=BIAS_FINAL;
                stop=15;
            }else if(n==27){
                trial_fault_at=stop=5;
                bias_fault=BIAS_PERIF_POWER;
            }else if(n==28){
                trial_fault_at=stop=10;
                bias_fault=BIAS_ECHO;
            }else if(n==29){
                bb80=0;
            }else if(n==30){
                p.bbpll_compare_latch[1]^=BIT(16);
            }else if(n==31){
                ana[1]^=BIT(16);
            }else if(n==32){
                now=r.deadline_ms-160;
                assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-ESTALE && !ana_writes);
                now=0;
            }
            if(n && n!=32){
                assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EIO);
                assert(s31_icg_bench_fault && !w.bias_test_seen && ana_commands==stop);
                assert(slave_writes==(unsigned)(stop>=5)+(unsigned)(stop>=10));
                assert(p.worker_bias_m0_store_pending==(stop>=5));
                assert(!memcmp(p.held_ana,reference,sizeof(reference)));
                unsigned stopped=writes;
                assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EIO);
                now=r.deadline_ms;
                s31_runtime_expiry_work(&p.expiry);
                assert(writes==stopped);
            }else{
                assert(!call(S31_PHY_WORKER_BIAS_TEST,NULL) && w.bias_test_seen);
                assert(ana_commands==15 && ana_writes==19 && slave_writes==2);
                assert(slave[0]==0x77 && slave[1]==0x77 && !p.worker_bias_m0_store_pending);
                assert(ana[0]==reference[1] && ana[1]==reference[2]);
                assert(ana[S31_ANA_CONF1/4]==0x2d && ana[S31_ANA_CONF2/4]==4);
                assert(!memcmp(p.held_ana,reference,sizeof(reference)));
                assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EALREADY && ana_writes==19);
            }
            continue;
        }
        if(n==1){
            now=r.deadline_ms-60;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-ESTALE && !ana_writes);
        }else if(n==2){
            ++w.generation;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-ESTALE && !ana_writes);
        }else if(n==3){
            bb80=0;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && !ana_writes);
        }else if(n>=4 && n<=12){
            static const unsigned stop[]={2,2,3,2,2,9,8,2,2};
            bias_fault=(enum bias_fault)(n-3);
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && s31_icg_bench_fault);
            assert(ana_writes==stop[n-4] && !w.bias_read_seen);
            assert(!memcmp(p.held_ana,reference,sizeof(reference)));
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && ana_writes==stop[n-4]);
        }else if(n==13){
            ana[0x20/4]^=1;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && !ana_writes);
        }else if(n==14){
            grant_lost=true;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && !ana_writes);
        }else if(release && n==15){
            pmu[0x208/4]=0x40000000;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && !ana_writes);
        }else if(release && n==16){
            bias_fault=BIAS_PERIF_POWER;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && ana_writes==2);
            assert(s31_icg_bench_fault && !w.bias_read_seen && !slave_writes);
        }else if(release==2 && n==17){
            p.bbpll_compare_latch[0]^=BIT(16);
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && !ana_writes);
        }else if(release==2 && n==18){
            ana[0]^=BIT(16);
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && !ana_writes);
        }else if(release==2 && n==19){
            bias_fault=BIAS_MASTER0_DRIFT;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && ana_writes==2);
            assert(s31_icg_bench_fault && !w.bias_read_seen && !slave_writes);
        }else if(release==2 && n==20){
            bias_fault=BIAS_FINAL_DATA;
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EIO && ana_commands==5);
            assert(s31_icg_bench_fault && !w.bias_read_seen && !slave_writes);
        }else{
            assert(!call(S31_PHY_WORKER_BIAS_READ,NULL) && w.bias_read_seen);
            if(release==2)
                assert(ana[0]==0x00c10866 && p.held_ana[S31_ANA_OBS_CTRL0]==ana[0] && !slave_writes);
            assert(ana_writes==9 && ana_commands==5 && writes==20);
            assert(ana[0x1c/4]==0x2d && p.held_ana[S31_ANA_OBS_CTRL1]==0x00c10866);
            assert(call(S31_PHY_WORKER_BIAS_READ,NULL)==-EALREADY && writes==20);
            if(n>=15){
                static const struct {
                    enum bias_fault fault;
                    unsigned at, commands, analog_stores, slave_stores;
                } cases[]={
                    {BIAS_OK,      0,  1,  2, 0}, /* Reg0 baseline drift */
                    {BIAS_OK,      0,  3,  4, 0}, /* Reg1 baseline drift */
                    {BIAS_ECHO,    5,  5,  6, 1},
                    {BIAS_BUSY,    5,  5,  6, 1},
                    {BIAS_LATE,    5,  5,  6, 1},
                    {BIAS_REPEAT,  7,  7,  8, 1}, /* Second reg0 read */
                    {BIAS_REPEAT,  9,  9, 10, 1}, /* Other byte after reg0 */
                    {BIAS_GRANT,   4,  4,  5, 0},
                    {BIAS_MARGIN,  4,  4,  5, 0},
                    {BIAS_GRANT,   5,  5,  6, 1},
                    {BIAS_DEADLINE,5,  5,  6, 1},
                    {BIAS_ECHO,   10, 10, 11, 2},
                    {BIAS_REPEAT, 12, 12, 13, 2}, /* Other byte after reg1 */
                    {BIAS_REPEAT, 14, 14, 15, 2}, /* Second reg1 read */
                    {BIAS_BBPLL,  15, 15, 18, 2}, /* Qualified mask, wrong exact word */
                    {BIAS_FINAL,   0, 15, 19, 2},
                };
                model_trial=true;
                ana_writes=ana_commands=0;
                if(n==15 || n==16){
                    now=n==15?r.deadline_ms:r.deadline_ms-160;
                    assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-ESTALE && !ana_writes);
                    continue;
                }
                if(n>=18 && n<34){
                    unsigned index=n-18;
                    if(index<2)slave[index]^=1;
                    bias_fault=cases[index].fault;
                    trial_fault_at=cases[index].at;
                    assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EIO && s31_icg_bench_fault);
                    assert(ana_commands==cases[index].commands);
                    assert(ana_writes==cases[index].analog_stores);
                    assert(slave_writes==cases[index].slave_stores && !w.bias_test_seen);
                    assert(p.held_ana[S31_ANA_OBS_CTRL1]==0x00c10866);
                    unsigned stopped=writes;
                    assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EIO && writes==stopped);
                    assert(pmu[0x1c/4]==0x5dc00000);
                    continue;
                }
                assert(!call(S31_PHY_WORKER_BIAS_TEST,NULL) && w.bias_test_seen);
                assert(ana_commands==15 && ana_writes==19 && slave_writes==2);
                assert(slave[0]==0x77 && slave[1]==0x77);
                assert(ana[0x1c/4]==0x2d && ana[1]==0x00c10866);
                u32 final[S31_ANA_OBS_COUNT];
                mutex_lock(&s31_icg_bench_lock);
                assert(!s31_prepared_ana_sample(&p,final));
                mutex_unlock(&s31_icg_bench_lock);
                assert(!memcmp(final,p.held_ana,sizeof(final)));
                assert(call(S31_PHY_WORKER_BIAS_TEST,NULL)==-EALREADY && ana_writes==19);
                if(n>=34){
                    model_bit1=true;model_control=control;
                    ana_writes=ana_commands=slave_writes=0;
                    if(n==35){
                        now=r.deadline_ms;
                        assert(call(next,NULL)==-ESTALE && !ana_writes);
                    }else if(n==36){
                        now=r.deadline_ms-160;
                        assert(call(next,NULL)==-ESTALE && !ana_writes);
                    }else if(n>=37){
                        if(n==37)
                            bias_fault=BIAS_FINAL;
                        else {
                            trial_fault_at=5+(n-38)/ARRAY_SIZE(bit1_faults);
                            bias_fault=bit1_faults[(n-38)%ARRAY_SIZE(bit1_faults)];
                        }
                        assert(call(next,NULL)==-EIO);
                        assert(s31_icg_bench_fault && p.worker_bias_bit1_attempted && !w.bias_bit1_seen);
                        assert(ana_commands==(trial_fault_at?trial_fault_at:15));
                        assert(ana_writes==(trial_fault_at?trial_fault_at+1+2*(trial_fault_at==15):19));
                        assert(slave_writes==(trial_fault_at && trial_fault_at<10?1:2));
                        assert(slave[0]==0x77 && p.held_ana[S31_ANA_OBS_CTRL1]==0x00c10866);
                        unsigned stopped=writes;
                        assert(call(next,NULL)==-EIO && writes==stopped);
                        now=r.deadline_ms;
                        s31_runtime_expiry_work(&p.expiry);
                        assert(writes==stopped && p.worker_bias_bit1_attempted);
                        continue;
                    }else{
                        assert(!call(next,NULL) && w.bias_bit1_seen);
                        assert(ana_commands==15 && ana_writes==19 && slave_writes==2);
                        assert(slave[0]==0x77 && slave[1]==0x77 && !p.worker_bias_bit1_attempted);
                        mutex_lock(&s31_icg_bench_lock);
                        assert(!s31_prepared_ana_sample(&p,final));
                        mutex_unlock(&s31_icg_bench_lock);
                        assert(!memcmp(final,p.held_ana,sizeof(final)));
                        assert(call(next,NULL)==-EALREADY && ana_writes==19);
                    }
                }
            }
            now=r.deadline_ms;
            mutex_lock(&s31_icg_bench_lock);
            assert(!s31_worker_clock_pair_restore(&p));
            assert(!s31_worker_fe_clock_restore(&p));
            assert(!s31_worker_rf_restore(&p));
            mutex_unlock(&s31_icg_bench_lock);
        }
        assert(pmu[0x1c/4]==0x5dc00000);
    }
    puts("S31_WORKER_BIAS_MODEL_PASS fixed read order, restoration and quarantine");
    puts("S31_WORKER_BIAS_RELEASE_MODEL_PASS exact released PMU, wrong-state and mid-command drift refusal, no slave stores");
    puts("S31_WORKER_BIAS_M0_MODEL_PASS exact dual latches, pre/mid-read drift and final data refusal, no slave stores");
    puts("S31_WORKER_BIAS_M0_TEST_MODEL_PASS dual latches, fixed stores, 32 fault and deadline cases including grant loss after each command, quarantine and no replay");
    puts("S31_WORKER_BIAS_M0_BIT_MODEL_PASS fixed changed-value/inverse, 21 fault/deadline cases and prerequisite enforcement");
    puts("S31_WORKER_BIAS_TEST_MODEL_PASS baseline, both fixed stores, independent readback and quarantine");
    puts("S31_WORKER_BIAS_BIT1_MODEL_PASS fixed transition, full checks and quarantine");
    printf("S31_WORKER_MASTER_TERMINAL_MODEL_PASS %u cases, pinned before store and no replay\n",
           MASTER_CASE_COUNT);
    for (unsigned code=0;code<64;code++) {
        struct s31_rc_trial trial={.chgp=(u8)(code*3+1)};
        u32 words[45];
        const u32 prefix[]={
            0x070267,0x01016b,0x73026b,0xba036b,0x88046b,0x01056b,0x11066b,0xfd076b,
            0xbb086b,0x02096b,0x080a6b,0x040b6b,0xa70c6b,0x7a0d6b,0xf40e6b,0x810f6b,
            0x680062,0xa80462,0x440b62,0x0a0d62,0x000f62,0x081562,0x700266,0x270267,
        };

        s31_worker_rc_params(code,trial.params);
        s31_worker_cmd_words(&trial,words);
        for (unsigned i=0;i<ARRAY_SIZE(prefix);i++)
            assert(words[i]==(prefix[i] | (i==20 ? (u32)trial.chgp<<16 : 0)));
        filter_expected_count=filter_changed=0;
        setup_filter(code);
        for (unsigned i=0;i<ARRAY_SIZE(filter_order);i++) {
            unsigned index=24+(i+8)%18;
            u32 value=filter_values[i]+(i==4 || i==5 ? 2 : 0);

            assert(words[index]==((value<<16) | (filter_order[i]<<8) | 0x67));
        }
        assert(words[42]==0x000663 && words[43]==0xaf006a && words[44]==0x7f016a);
    }
    assert(sniffer_coverage==((1ULL<<SNIFF_END)-2));
    printf("S31_WORKER_MAC_RX_SNIFFER_MODEL_PASS %u cases, exact policy edges and terminal pinning\n",
           SNIFF_END-1);
    assert(window_coverage==((1ULL<<WIN_END)-2));
    printf("S31_WORKER_MAC_RX_WINDOW_MODEL_PASS %u cases, fixed snapshots and guarded stores\n", REL_OK-1);
    printf("S31_WORKER_MAC_RX_RELEASE_MODEL_PASS %u cases, exact FE edges and terminal pinning\n", WIN_END-REL_OK);
    assert(iso_coverage==((1ULL<<ISO_END)-2));
    printf("S31_WORKER_MAC_TX_ISOLATION_MODEL_PASS %u cases, ordered read-only snapshots and pinning\n",
           ISO_END-1);
    assert(enable_coverage==((1ULL<<ENABLE_END)-2));
    printf("S31_WORKER_MAC_RX_ENABLE_MODEL_PASS %u cases, ordered checkpoints and terminal pinning\n",
           ENABLE_END-1);
    assert(reload_coverage==((1ULL<<RELOAD_END)-2));
    printf("S31_WORKER_MAC_RX_RELOAD_MODEL_PASS %u cases, bounded disabled reload and pinning\n",
           RELOAD_END-1);
    assert(state_coverage==((1ULL<<STATE_END)-2));
    printf("S31_WORKER_MAC_RX_STATE_MODEL_PASS %u cases, exact reads and terminal pinning\n", STATE_END-1);
    assert(ch7_coverage);
    puts("S31_WORKER_RFPLL_CH7_MODEL_PASS fixed channel 7 exact masked SDM stores and complete joint RX inverse");
    assert(joint_coverage==((1ULL<<JOINT_END)-2));
    printf("S31_WORKER_MAC_ON_RX_MODEL_PASS %u cases, exact stores, guard drift and pinning\n", JOINT_END-1);
    assert(base_coverage==((1ULL<<BASE_END)-2));
    printf("S31_WORKER_MAC_ON_BASE_MODEL_PASS %u cases, exact stores, barriers and terminal pin\n", BASE_END-1);
    assert(clock_coverage==((1ULL<<CLOCK_END)-2));
    printf("S31_WORKER_MAC_CLOCK_MODEL_PASS %u cases, exact phase guard and stores\n", CLOCK_END-1);
    assert(response_coverage==GENMASK(RESPONSE_END-1, 1));
    printf("S31_WORKER_MAC_RESPONSE_MODEL_PASS %u cases, exact reads, release and terminal handling\n",
           RESPONSE_END-1);
    assert(tx_coverage==GENMASK(TX_END-1, 1));
    printf("S31_WORKER_MAC_TX_MODEL_PASS %u cases, exact reads, release and terminal handling\n", TX_END-1);
    assert(policy_coverage==GENMASK(POLICY_END-1, 1));
    printf("S31_WORKER_MAC_POLICY_MODEL_PASS %u cases, exact reads and release\n", POLICY_END-1);
    assert(mac_coverage==GENMASK(MAC_END-1, 1));
    printf("S31_WORKER_MAC_RX_PREP_MODEL_PASS %u cases, MMIO order, inverse and pinning\n", MAC_END-1);
    assert(analog_rx_coverage==GENMASK(RX_ANALOG_END-1, 1));
    printf("S31_WORKER_RX_ANALOG_MODEL_PASS %u cases, exact PBUS, raw samples and quarantine\n",
           RX_ANALOG_END-1);
    assert(active_coverage==GENMASK(ACTIVE_CASE_END-1, 1));
    printf("S31_WORKER_RX_ACTIVE_MODEL_PASS %u cases, exact inverse and quarantine\n",
           ACTIVE_CASE_END-1);
    puts("S31_WORKER_RX_BOOTSTRAP_MODEL_PASS exact stores, strobe self-clear, readback and guard failures");
    puts("S31_WORKER_SAR2_XTAL_PREP_MODEL_PASS conditional write, readback, route, guard and passive XTAL");
    puts("S31_WORKER_POST_CAP_PREP_MODEL_PASS 64 RC codes, FE ordering, readback and guard loss");
    printf("S31_WORKER_RFPLL_FREQ_MODEL_PASS %u cases\n", FREQ_CASE_COUNT);
    printf("S31_WORKER_RFPLL_CAP_TRANSFER_MODEL_PASS %u cases\n", CAP_CASE_END-CAP_HIGH);
    printf("S31_WORKER_RFPLL_CHGP_MODEL_PASS %u cases including all 32 result codes\n",
           RFPLL_CASE_COUNT);
    printf("S31_WORKER_FILTER_MODEL_PASS %u cases including all 64 RC codes\n", FILTER_CASE_COUNT);
    printf("S31_WORKER_RC_MODEL_PASS %u cases and all 64 parameter inputs\n", RC_CASE_COUNT-1);
    printf("S31_WORKER_TSENS_CONTINUOUS_MODEL_PASS %u cases\n", MEASURE_CASE_COUNT-1);
    printf("S31_WORKER_TSENS_DAC_MODEL_PASS %u cases\n", TSENS_CASE_COUNT-1);
    printf("S31_WORKER_ANALOG_INVENTORY_MODEL_PASS %u cases\n", ANALOG_CASE_COUNT-1);
    printf("S31_WORKER_PWDET_FE_PARTIAL_MODEL_PASS %u cases\n", PARTIAL_CASE_COUNT-1);
    printf("S31_WORKER_PWDET_FE_INVENTORY_MODEL_PASS %u cases, checked read-only terminal samples\n",
           INVENTORY_CASE_COUNT-1);
    printf("S31_WORKER_ADC_DIGITAL_MODEL_PASS %u cases, four exact stores and no replay\n",
           ADC_CASE_COUNT);
    printf("S31_WORKER_POWERED_REG4_MODEL_PASS %u cases, exact powered context and no replay\n",
           POWERED_CASE_COUNT);
    printf("S31_WORKER_BBPLL_REG4_MODEL_PASS %u cases, read boundaries, exact restore and quarantine\n", REG4_CASE_COUNT);
    printf("S31_WORKER_SW_TIMING_MODEL_PASS %u cases, eight stores and quarantine\n", SW_CASE_COUNT);
    printf("S31_WORKER_PBUS_GROUP_MODEL_PASS %u cases, all 21 stores and quarantine\n", GROUP_CASE_COUNT);
    printf("S31_WORKER_PBUS_INVERSE_MODEL_PASS %u cases, all nine stores and quarantine\n", PBUS_CASE_COUNT);
    printf("S31_WORKER_RF_PWR_MODEL_PASS %u cases, per-read health, split deadlines, exact held latches and restore boundaries\n", RF_FAULT_COUNT);
    printf("S31_WORKER_RF_OBSERVE_MODEL_PASS %u cases, powered reads, inverse and quarantine\n", OBS_PBUS_OK-1);
    printf("S31_WORKER_PBUS_READ_MODEL_PASS %u cases, exact two-pass reads, no writes, refusal and quarantine\n", OBS_CASE_COUNT-OBS_PBUS_OK);
    puts("S31_WORKER_BIAS_VENDOR_MODEL_PASS 25 commands, grant loss at every command, wrong readback, profile gating and quarantine");
    puts("S31_WORKER_BIAS_CONTROL_MODEL_PASS unchanged reg1, identical full checks and quarantine");

}
"""
with tempfile.TemporaryDirectory(prefix="s31-worker-bb-") as tmp:
    path=pathlib.Path(tmp)
    (path/"test.c").write_text(prefix+uapi+dt_defs+fn+dt_mock+profile+register+test)
    builds=(["-O0"],) if sys.argv[2:] in (["--quick"], ["--d75-only"], ["--d92-only"], ["--d93-only"]) else (
        ["-O2"],
        ["-O2","-g","-fsanitize=address,undefined","-fno-sanitize-recover=all","-fno-omit-frame-pointer","-no-pie"],
    )
    for flags in builds:
        subprocess.run(["cc","-std=gnu11","-Wall","-Wextra","-Werror",*flags,"-I",str(root/"drivers/soc"),str(path/"test.c"),"-o",str(path/"test")],check=True)
        subprocess.run([str(path/"test"), *sys.argv[2:]] if sys.argv[2:] in (["--profile-only"], ["--d75-only"], ["--d92-only"], ["--d93-only"], ["--d94-only"])
                       else [str(path/"test")], check=True)
