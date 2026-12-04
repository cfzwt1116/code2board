/* 手写样例：温湿度显示器。正式提交前替换为 CubeMX 实际生成并调通的工程 */
#include "main.h"
#include <stdio.h>
#include <string.h>
#include "ssd1306.h"
#include "sht30.h"

I2C_HandleTypeDef hi2c1;
UART_HandleTypeDef huart1;

static void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_I2C1_Init(void);
static void MX_USART1_UART_Init(void);

int main(void)
{
  HAL_Init();
  SystemClock_Config();
  MX_GPIO_Init();
  MX_I2C1_Init();
  MX_USART1_UART_Init();

  ssd1306_Init(&hi2c1);
  char line[32];
  float t = 0, h = 0;

  while (1)
  {
    if (sht30_Read(&hi2c1, &t, &h) == HAL_OK)
    {
      snprintf(line, sizeof line, "T=%.1fC H=%.0f%%", t, h);
      ssd1306_WriteLine(&hi2c1, 0, line);
      HAL_UART_Transmit(&huart1, (uint8_t *)line, (uint16_t)strlen(line), 100);
    }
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
  hi2c1.Instance = I2C1;
  hi2c1.Init.ClockSpeed = 400000;
  if (HAL_I2C_Init(&hi2c1) != HAL_OK) Error_Handler();
}

static void MX_USART1_UART_Init(void)
{
  huart1.Instance = USART1;
  huart1.Init.BaudRate = 115200;
  if (HAL_UART_Init(&huart1) != HAL_OK) Error_Handler();
}

static void MX_GPIO_Init(void) { /* CubeMX 生成：PC13 推挽输出，PB12 上拉输入 */ }
static void SystemClock_Config(void) { /* CubeMX 生成：HSE 8MHz → PLL 72MHz */ }
void Error_Handler(void) { while (1) {} }
