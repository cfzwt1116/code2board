#pragma once

#include <stddef.h>
#include "stm32f1xx_hal.h"

void Board_Init(void);
void Board_UART(UART_HandleTypeDef *h, USART_TypeDef *instance);
void Error_Handler(void);

/* Bounded log formatter. Each '#' consumes one unsigned value. */
void Board_Format(char *dst, size_t capacity, const char *pattern, const unsigned *values);
