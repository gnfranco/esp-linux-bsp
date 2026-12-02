// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include <stdio.h>
#include <string.h>

#include <stdbool.h>
#include <stdint.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;
#include "esp32s31-wifi-rx-dma.h"

static u32 get_le32(const u8 *bytes)
{
	return (u32)bytes[0] | (u32)bytes[1] << 8 |
	       (u32)bytes[2] << 16 | (u32)bytes[3] << 24;
}

static void check_chain(u64 base)
{
	u8 output[S31_RX_DMA_DESC_BYTES];
	const u64 buffers = base + sizeof(output);
	u32 desc = base;

	assert(s31_rx_dma_build(output, base, buffers));
	for (unsigned int i = 0; i < 4; i++) {
		const u8 *words = output + (desc - base);
		const u32 control = get_le32(words);

		assert(desc == base + 12 * i);
		assert(control == 0x822a08a8);
		assert((control & 0x3fff) == 2216);
		assert(((control >> 14) & 0x3fff) == 2216);
		assert(get_le32(words + 4) == buffers + 2216 * i);
		desc = get_le32(words + 8);
	}
	assert(desc == 0);
}

int main(void)
{
	const u64 base = S31_RX_DMA_POOL_START;
	const u64 buffers = base + S31_RX_DMA_DESC_BYTES;
	const u64 end = S31_RX_DMA_POOL_END;
	u8 output[S31_RX_DMA_DESC_BYTES], original[sizeof(output)];

	check_chain(base);
	check_chain(end - S31_RX_DMA_BYTES);

	memset(output, 0xab, sizeof(output));
	memcpy(original, output, sizeof(output));
	assert(!s31_rx_dma_build(output, base - 4, buffers));
	assert(!s31_rx_dma_build(output, end - 44, buffers));
	assert(!s31_rx_dma_build(output, base + 2, buffers));
	assert(!s31_rx_dma_build(output, base, buffers + 2));
	assert(!s31_rx_dma_build(output, base, end - S31_RX_DMA_BUF_BYTES + 4));
	assert(!s31_rx_dma_build(output, base, buffers - 4));
	assert(!s31_rx_dma_build(output, buffers + 4, buffers));
	assert(!s31_rx_dma_build(output, base, 0x50000000));
	assert(!s31_rx_dma_build(output, base, base + (1ULL << 32)));
	assert(!s31_rx_dma_build(output, UINT64_MAX - 3, buffers));
	assert(!memcmp(output, original, sizeof(output)));
	puts("S31_RX_DMA_MODEL_PASS");
}
