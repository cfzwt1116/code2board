/* STM32F103C8 • OLED + SHT30 */
#include "main.h"
#include <string.h>
#include "ssd1306.h"
#include "sht30.h"

I2C_HandleTypeDef hi2c1;
UART_HandleTypeDef huart1;

static void MX_I2C1_Init(void);

int main(void)
{
  Board_Init();
  GPIO_InitTypeDef key = {.Pin = KEY_Pin, .Mode = GPIO_MODE_INPUT, .Pull = GPIO_PULLUP};
  HAL_GPIO_Init(KEY_GPIO_Port, &key);
  MX_I2C1_Init();
  Board_UART(&huart1, USART1);

  ssd1306_Init(&hi2c1);
  char line[40];
  float t = 0, h = 0;

  while (1)
  {
    if (sht30_Read(&hi2c1, &t, &h) == HAL_OK)
    {
      int tenths = (int)(t * 10 + (t < 0 ? -0.5f : 0.5f));
      unsigned mag = (unsigned)(tenths < 0 ? -tenths : tenths);
      Board_Format(line, sizeof line, tenths < 0 ? "T=-#.#C H=#%\r\n" : "T=#.#C H=#%\r\n",
                   (unsigned[]){mag / 10, mag % 10, (unsigned)(h + 0.5f)});
    }
    else strcpy(line, "ERR\r\n");
    ssd1306_WriteLine(&hi2c1, 2, line);
    HAL_UART_Transmit(&huart1, (uint8_t *)line, (uint16_t)strlen(line), 100);
    if (HAL_GPIO_ReadPin(KEY_GPIO_Port, KEY_Pin) == GPIO_PIN_RESET)
    {
      ssd1306_Clear(&hi2c1);
    }
    HAL_GPIO_TogglePin(LED_GPIO_Port, LED_Pin);
    HAL_Delay(1000);
  }
}

static void MX_I2C1_Init(void)
{
  __HAL_RCC_I2C1_CLK_ENABLE();
  GPIO_InitTypeDef io = {.Pin = GPIO_PIN_6 | GPIO_PIN_7, .Mode = GPIO_MODE_AF_OD,
                         .Speed = GPIO_SPEED_FREQ_HIGH};
  HAL_GPIO_Init(GPIOB, &io);
  hi2c1.Instance = I2C1;
  hi2c1.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
  hi2c1.Init.DutyCycle = I2C_DUTYCYCLE_2;
  hi2c1.Init.ClockSpeed = 400000;
  if (HAL_I2C_Init(&hi2c1) != HAL_OK) Error_Handler();
}
