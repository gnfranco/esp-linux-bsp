/* SPDX-License-Identifier: Apache-2.0 */
/* CPU-only test of the actual vendor parameter-copy leaf. No RF calls. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

extern uint8_t phy_param[492];
extern void register_chipv7_phy_init_param(const uint8_t *init);
static const struct { unsigned src, dst, size; } ranges[] = {
    {0,78,1}, {2,80,18}, {24,100,1}, {25,110,14},
    {39,124,14}, {53,138,14}, {67,101,9}
};

int main(void)
{
    uint8_t baseline[492], expect[492], input[128], before[128];
    unsigned i,j;
    memcpy(baseline,phy_param,sizeof(baseline));
    for (j=0;j<3;j++) {
        for(i=0;i<sizeof(input);i++)
            input[i]=(uint8_t)(i*37u+j*73u);
        memcpy(before,input,sizeof(input));
        memcpy(expect,phy_param,sizeof(expect));
        for(i=0;i<sizeof(ranges)/sizeof(ranges[0]);i++)
            memcpy(expect+ranges[i].dst,input+ranges[i].src,ranges[i].size);
        register_chipv7_phy_init_param(input);
        if(memcmp(expect,phy_param,sizeof(expect)) ||
           memcmp(before,input,sizeof(input))) return 1;
        printf("PHY_PARAM_COPY_PASS pattern=%u bytes=71\n",j);
    }
    memcpy(phy_param,baseline,sizeof(baseline));
    puts("S31_PHY_PARAMETER_LEAF_PASS");
    return 0;
}
