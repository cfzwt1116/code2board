/* 0.96 寸 OLED（SSD1306，128x64，I2C）最小驱动 */
#include "ssd1306.h"

#define SSD1306_I2C_ADDR (0x3C << 1)

static HAL_StatusTypeDef cmd(I2C_HandleTypeDef *hi2c, uint8_t c)
{
  uint8_t buf[2] = {0x00, c};
  return HAL_I2C_Master_Transmit(hi2c, SSD1306_I2C_ADDR, buf, 2, 10);
}

void ssd1306_Init(I2C_HandleTypeDef *hi2c)
{
  cmd(hi2c, 0xAE); /* display off */
  cmd(hi2c, 0x8D); cmd(hi2c, 0x14); /* charge pump */
  cmd(hi2c, 0xAF); /* display on */
}

void ssd1306_Clear(I2C_HandleTypeDef *hi2c) { (void)hi2c; }
void ssd1306_WriteLine(I2C_HandleTypeDef *hi2c, uint8_t row, const char *s) { (void)hi2c; (void)row; (void)s; }
