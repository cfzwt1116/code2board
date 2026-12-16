/* ADC potentiometer, UART telemetry and TX-only debug channel. */
#include "board.h"
#include <string.h>

#define LED_Pin GPIO_PIN_13
#define LED_GPIO_Port GPIOC
#define POT_Pin GPIO_PIN_1
#define POT_GPIO_Port GPIOA
#define TX_DEBUG_Pin GPIO_PIN_2
#define TX_DEBUG_GPIO_Port GPIOA

static ADC_HandleTypeDef hadc1;
static UART_HandleTypeDef huart1, huart2;

static void pot_init(void)
{
    __HAL_RCC_ADC_CONFIG(RCC_ADCPCLK2_DIV6);
    __HAL_RCC_ADC1_CLK_ENABLE();
    GPIO_InitTypeDef io = {.Mode = GPIO_MODE_ANALOG, .Pin = POT_Pin};
    HAL_GPIO_Init(POT_GPIO_Port, &io);
    hadc1.Instance = ADC1;
    hadc1.Init.ExternalTrigConv = ADC_SOFTWARE_START;
    hadc1.Init.DataAlign = ADC_DATAALIGN_RIGHT;
    hadc1.Init.NbrOfConversion = 1;
    ADC_ChannelConfTypeDef input = {.Channel = ADC_CHANNEL_1, .Rank = ADC_REGULAR_RANK_1,
                                   .SamplingTime = ADC_SAMPLETIME_55CYCLES_5};
    if (HAL_ADC_Init(&hadc1) != HAL_OK || HAL_ADC_ConfigChannel(&hadc1, &input) != HAL_OK
        || HAL_ADCEx_Calibration_Start(&hadc1) != HAL_OK) Error_Handler();
}

int main(void)
{
    Board_Init();
    Board_UART(&huart1, USART1);
    Board_UART(&huart2, USART2);
    pot_init();
    for (;;) {
        char line[40];
        if (HAL_ADC_Start(&hadc1) != HAL_OK || HAL_ADC_PollForConversion(&hadc1, 20) != HAL_OK)
            Error_Handler();
        unsigned raw = HAL_ADC_GetValue(&hadc1);
        HAL_ADC_Stop(&hadc1);
        Board_Format(line, sizeof line, "POT # mV\r\n", (unsigned[]){(raw * 3300 + 2047) / 4095});
        HAL_UART_Transmit(&huart1, (uint8_t *)line, (uint16_t)strlen(line), 100);
        Board_Format(line, sizeof line, "DEBUG ADC1_IN1=#\r\n", &raw);
        HAL_UART_Transmit(&huart2, (uint8_t *)line, (uint16_t)strlen(line), 100);
        HAL_GPIO_TogglePin(LED_GPIO_Port, LED_Pin);
        HAL_Delay(250);
    }
}
