/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include "esp32s31-wifi-irq-state.h"

static struct esp_wifi_irq_group group;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

static void *producer(void *arg)
{
	unsigned int bit = *(unsigned int *)arg;

	for (int i = 0; i < 1000; i++) {
		assert(!pthread_mutex_lock(&lock));
		assert(esp_wifi_irq_observe(&group, bit));
		assert(!pthread_mutex_unlock(&lock));
	}
	return NULL;
}

int main(void)
{
	struct esp_wifi_irq_token first, second, old, newer;
	unsigned int bits = 0, mac = ESP_WIFI_IRQ_MAC, pwr = ESP_WIFI_IRQ_PWR;
	pthread_t a, b;

	assert(!esp_wifi_irq_start(&group, false));
	assert(esp_wifi_irq_start(&group, true));
	assert(!esp_wifi_irq_start(&group, true));
	assert(esp_wifi_irq_observe(&group, mac));
	assert(esp_wifi_irq_observe(&group, pwr));
	assert(!esp_wifi_irq_claim(&group, false, &first, &bits));
	assert(esp_wifi_irq_claim(&group, true, &first, &bits));
	assert(bits == ESP_WIFI_IRQ_ALL);
	assert(!esp_wifi_irq_claim(&group, true, &second, &bits));
	assert(!pthread_create(&a, NULL, producer, &mac));
	assert(!pthread_create(&b, NULL, producer, &pwr));
	assert(!pthread_join(a, NULL));
	assert(!pthread_join(b, NULL));
	assert(esp_wifi_irq_complete(&group, first, true));
	assert(group.phase == ESP_WIFI_IRQ_PENDING);
	assert(esp_wifi_irq_claim(&group, true, &second, &bits));
	assert(bits == ESP_WIFI_IRQ_ALL && second.sequence == first.sequence + 1);
	assert(!esp_wifi_irq_complete(&group, first, true));
	assert(esp_wifi_irq_complete(&group, second, true));
	assert(group.phase == ESP_WIFI_IRQ_ARMED);
	assert(!esp_wifi_irq_complete(&group, second, true));
	assert(esp_wifi_irq_observe(&group, mac));
	assert(esp_wifi_irq_claim(&group, true, &old, &bits));
	assert(!esp_wifi_irq_stop(&group, false));
	assert(group.phase == ESP_WIFI_IRQ_FAULT);
	assert(!esp_wifi_irq_complete(&group, old, true));
	assert(!esp_wifi_irq_start(&group, true));
	assert(esp_wifi_irq_stop(&group, true));
	assert(esp_wifi_irq_start(&group, true));
	assert(esp_wifi_irq_observe(&group, pwr));
	assert(esp_wifi_irq_claim(&group, true, &newer, &bits));
	assert(newer.epoch != old.epoch && newer.sequence == 1);
	assert(!esp_wifi_irq_complete(&group, old, true));
	assert(!esp_wifi_irq_complete(&group, newer, false));
	assert(group.phase == ESP_WIFI_IRQ_FAULT);
	assert(!esp_wifi_irq_observe(&group, mac));
	assert(esp_wifi_irq_stop(&group, true));
	assert(!esp_wifi_irq_observe(&group, mac));
	assert(group.phase == ESP_WIFI_IRQ_FAULT);
	assert(esp_wifi_irq_stop(&group, true));
	assert(esp_wifi_irq_start(&group, true));
	assert(!esp_wifi_irq_observe(&group, 4));
	assert(group.phase == ESP_WIFI_IRQ_FAULT);
	assert(esp_wifi_irq_stop(&group, true));
	assert(esp_wifi_irq_start(&group, true));
	assert(esp_wifi_irq_observe(&group, mac));
	group.sequence = U64_MAX;
	assert(!esp_wifi_irq_claim(&group, true, &newer, &bits));
	assert(group.phase == ESP_WIFI_IRQ_FAULT);
	assert(esp_wifi_irq_stop(&group, true));
	group.epoch = U64_MAX;
	assert(!esp_wifi_irq_start(&group, true));
	assert(group.phase == ESP_WIFI_IRQ_FAULT);
	puts("S31_WIFI_IRQ_GROUP_MODEL_PASS");
	return 0;
}
