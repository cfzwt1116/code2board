#include "board.h"

/* The STM32 startup calls __libc_init_array. The examples have no CRT hardware hooks. */
void _init(void) {}

void Board_Format(char *dst, size_t capacity, const char *pattern, const unsigned *values)
{
    if (!capacity) return;
    char *limit = dst + capacity - 1;
    while (*pattern && dst < limit) {
        if (*pattern == '#') {
            unsigned n = *values++;
            char digits[10];
            unsigned used = 0;
            do {
                digits[used++] = (char)('0' + n % 10);
                n /= 10;
            } while (n);
            while (used && dst < limit) *dst++ = digits[--used];
        } else {
            *dst++ = *pattern;
        }
        ++pattern;
    }
    *dst = '\0';
}

void Error_Handler(void)
{
    __disable_irq();
    for (;;) {}
}

void SysTick_Handler(void)
{
    HAL_IncTick();
}

void Board_Init(void)
{
    HAL_Init();
    RCC_OscInitTypeDef osc = {
        .OscillatorType = RCC_OSCILLATORTYPE_HSE,
        .HSEState = RCC_HSE_ON,
        .PLL = {.PLLState = RCC_PLL_ON, .PLLSource = RCC_PLLSOURCE_HSE,
                .PLLMUL = RCC_PLL_MUL9}
    };
    if (HAL_RCC_OscConfig(&osc) != HAL_OK) Error_Handler();
    RCC_ClkInitTypeDef clocks = {
        .ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2,
        .SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK,
        .AHBCLKDivider = RCC_SYSCLK_DIV1, .APB1CLKDivider = RCC_HCLK_DIV2, .APB2CLKDivider = RCC_HCLK_DIV1
    };
    if (HAL_RCC_ClockConfig(&clocks, FLASH_LATENCY_2) != HAL_OK) Error_Handler();
    __HAL_RCC_AFIO_CLK_ENABLE();
    __HAL_AFIO_REMAP_SWJ_NOJTAG();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();
    __HAL_RCC_GPIOC_CLK_ENABLE();
    GPIO_InitTypeDef led = {.Pin = GPIO_PIN_13, .Mode = GPIO_MODE_OUTPUT_PP, .Speed = GPIO_SPEED_FREQ_LOW};
    HAL_GPIO_WritePin(GPIOC, GPIO_PIN_13, GPIO_PIN_SET);
    HAL_GPIO_Init(GPIOC, &led);
}

void Board_UART(UART_HandleTypeDef *h, USART_TypeDef *instance)
{
    GPIO_InitTypeDef pin = {.Mode = GPIO_MODE_AF_PP, .Speed = GPIO_SPEED_FREQ_HIGH};
    if (instance == USART1) {
        __HAL_RCC_USART1_CLK_ENABLE();
        pin.Pin = GPIO_PIN_9;
        HAL_GPIO_Init(GPIOA, &pin);
        pin.Pin = GPIO_PIN_10;
        pin.Mode = GPIO_MODE_INPUT;
        pin.Pull = GPIO_PULLUP;
    } else if (instance == USART2) {
        __HAL_RCC_USART2_CLK_ENABLE();
        pin.Pin = GPIO_PIN_2;
    } else {
        Error_Handler();
    }
    HAL_GPIO_Init(GPIOA, &pin);
    h->Instance = instance;
    h->Init = (UART_InitTypeDef){
        .BaudRate = 115200, .WordLength = UART_WORDLENGTH_8B, .StopBits = UART_STOPBITS_1,
        .Parity = UART_PARITY_NONE, .Mode = instance == USART1 ? UART_MODE_TX_RX : UART_MODE_TX,
        .HwFlowCtl = UART_HWCONTROL_NONE, .OverSampling = UART_OVERSAMPLING_16
    };
    if (HAL_UART_Init(h) != HAL_OK) Error_Handler();
}
