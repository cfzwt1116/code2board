/* DHT11 + two active-high logic outputs for external driver modules. */
#include "board.h"
#include <string.h>

#define LED_Pin GPIO_PIN_13
#define LED_GPIO_Port GPIOC
#define DHT_Pin GPIO_PIN_0
#define DHT_GPIO_Port GPIOA
#define RELAY_Pin GPIO_PIN_0
#define RELAY_GPIO_Port GPIOB
#define BEEP_Pin GPIO_PIN_1
#define BEEP_GPIO_Port GPIOB

static UART_HandleTypeDef huart1;

/* One open-drain output with an external pull-up. Read the actual level on IDR. */
static int wait_for(GPIO_PinState state)
{
    uint32_t start = DWT->CYCCNT;
    for (unsigned i = 0; i < 5000; ++i) {
        if (HAL_GPIO_ReadPin(DHT_GPIO_Port, DHT_Pin) == state) return 1;
        if ((uint32_t)(DWT->CYCCNT - start) > 120 * (SystemCoreClock / 1000000)) break;
    }
    return 0;
}

static int dht11_read(uint8_t *temp, uint8_t *rh)
{
    uint8_t frame[5] = {0};
    HAL_GPIO_WritePin(DHT_GPIO_Port, DHT_Pin, GPIO_PIN_RESET);
    HAL_Delay(20);
    HAL_GPIO_WritePin(DHT_GPIO_Port, DHT_Pin, GPIO_PIN_SET);
    if (!wait_for(GPIO_PIN_SET) || !wait_for(GPIO_PIN_RESET)
        || !wait_for(GPIO_PIN_SET) || !wait_for(GPIO_PIN_RESET)) return 0;
    for (unsigned bit = 0; bit < 40; ++bit) {
        if (!wait_for(GPIO_PIN_SET)) return 0;
        uint32_t start = DWT->CYCCNT;
        if (!wait_for(GPIO_PIN_RESET)) return 0;
        unsigned high = (uint32_t)(DWT->CYCCNT - start) > 48 * (SystemCoreClock / 1000000);
        frame[bit / 8] = (uint8_t)((frame[bit / 8] << 1) | high);
    }
    if ((uint8_t)(frame[0] + frame[1] + frame[2] + frame[3]) != frame[4]) return 0;
    *temp = frame[2];
    *rh = frame[0];
    return 1;
}

int main(void)
{
    Board_Init();
    Board_UART(&huart1, USART1);
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
    GPIO_InitTypeDef pins = {.Mode = GPIO_MODE_OUTPUT_PP, .Pin = RELAY_Pin | BEEP_Pin,
                             .Speed = GPIO_SPEED_FREQ_LOW};
    HAL_GPIO_WritePin(GPIOB, pins.Pin, GPIO_PIN_RESET);
    HAL_GPIO_Init(GPIOB, &pins);
    pins.Pin = DHT_Pin;
    pins.Mode = GPIO_MODE_OUTPUT_OD;
    HAL_GPIO_WritePin(DHT_GPIO_Port, DHT_Pin, GPIO_PIN_SET);
    HAL_GPIO_Init(DHT_GPIO_Port, &pins);
    HAL_Delay(2000);
    for (;;) {
        char line[48];
        uint8_t temp = 0, rh = 0;
        int ok = dht11_read(&temp, &rh);
        int alarm = ok && temp >= 30;
        HAL_GPIO_WritePin(RELAY_GPIO_Port, RELAY_Pin, alarm ? GPIO_PIN_SET : GPIO_PIN_RESET);
        HAL_GPIO_WritePin(BEEP_GPIO_Port, BEEP_Pin, alarm ? GPIO_PIN_SET : GPIO_PIN_RESET);
        HAL_GPIO_TogglePin(LED_GPIO_Port, LED_Pin);
        if (ok) Board_Format(line, sizeof line, "DHT11 T=# H=# ALARM=#\r\n", (unsigned[]){temp, rh, alarm});
        else strcpy(line, "DHT11 ERROR\r\n");
        HAL_UART_Transmit(&huart1, (uint8_t *)line, (uint16_t)strlen(line), 100);
        HAL_Delay(2200);
    }
}
