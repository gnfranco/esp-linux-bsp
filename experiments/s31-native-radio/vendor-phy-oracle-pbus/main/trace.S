
.text
.macro trace_wrapper name, id
.global __wrap_\name
.type __wrap_\name, @function
.balign 4
__wrap_\name:
    addi sp, sp, -64
    sw ra,60(sp)
    sw a0,0(sp)
    sw a1,4(sp)
    sw a2,8(sp)
    sw a3,12(sp)
    sw a4,16(sp)
    sw a5,20(sp)
    sw a6,24(sp)
    sw a7,28(sp)
    li a0,\id
    mv a1,ra
    mv a2,sp
    call oracle_trace_enter
    sw a0,32(sp)
    lw a0,0(sp)
    lw a1,4(sp)
    lw a2,8(sp)
    lw a3,12(sp)
    lw a4,16(sp)
    lw a5,20(sp)
    lw a6,24(sp)
    lw a7,28(sp)
    call __real_\name
    sw a0,36(sp)
    sw a1,40(sp)
    lw a0,32(sp)
    lw a1,36(sp)
    call oracle_trace_exit
    lw a0,36(sp)
    lw a1,40(sp)
    lw ra,60(sp)
    addi sp,sp,64
    ret
.size __wrap_\name, .-__wrap_\name
.endm
trace_wrapper phy_pbus_clear_reg, 0
trace_wrapper phy_i2c_clk_sel, 1
trace_wrapper phy_i2c_bbpll_set, 2
trace_wrapper phy_adc_rate_set, 3
trace_wrapper phy_i2cmst_reg_init, 4
trace_wrapper phy_pwdet_reg_init, 5
trace_wrapper phy_fe_reg_init, 6
trace_wrapper phy_tsens_read_init, 7
trace_wrapper phy_tx_pwctrl_bg_init, 8
trace_wrapper phy_i2c_rc_cal_set, 9
trace_wrapper phy_filter_dcap_set, 10
trace_wrapper phy_i2c_init1, 11
trace_wrapper phy_rfpll_chgp_cal, 12
