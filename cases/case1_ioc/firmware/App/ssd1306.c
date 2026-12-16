/* 0.96 寸 OLED（SSD1306，128x64，I2C）最小驱动 */
#include "ssd1306.h"
#include <string.h>

#define SSD1306_I2C_ADDR (0x3C << 1)

static HAL_StatusTypeDef cmd(I2C_HandleTypeDef *hi2c, uint8_t c)
{
  uint8_t buf[2] = {0x00, c};
  return HAL_I2C_Master_Transmit(hi2c, SSD1306_I2C_ADDR, buf, 2, 10);
}

void ssd1306_Init(I2C_HandleTypeDef *hi2c)
{
  static const uint8_t setup[] = {0xAE,0xD5,0x80,0xA8,63,0xD3,0,0x40,0x8D,0x14,
    0x20,2,0xA1,0xC8,0xDA,0x12,0x81,0x7F,0xD9,0xF1,0xDB,0x40,0xA4,0xA6};
  HAL_Delay(100);
  for (unsigned i = 0; i < sizeof setup; ++i) cmd(hi2c, setup[i]);
  ssd1306_Clear(hi2c);
  cmd(hi2c, 0xAF);
}

void ssd1306_Clear(I2C_HandleTypeDef *hi2c)
{
  for (unsigned i = 0; i < 8; ++i) ssd1306_WriteLine(hi2c, i, "");
}

void ssd1306_WriteLine(I2C_HandleTypeDef *hi2c, uint8_t row, const char *s)
{
  static const char chars[] = "0123456789THC=-.%ER";
  static const uint8_t glyphs[][5] = {
    {62,65,65,65,62},{0,66,127,64,0},{98,81,73,73,70},{34,65,73,73,54},{24,20,18,127,16},
    {39,69,69,69,57},{62,73,73,73,48},{1,113,9,5,3},{54,73,73,73,54},{6,73,73,73,62},
    {1,1,127,1,1},{127,8,8,8,127},{62,65,65,65,34},{20,20,20,20,20},{8,8,8,8,8},
    {0,96,96,0,0},{99,19,8,100,99},{127,73,73,73,65},{127,9,25,41,70}
  };
  uint8_t data[129] = {0x40};
  if (row >= 8) return;
  for (unsigned i = 0; i < 21 && s[i]; ++i) {
    const char *p = strchr(chars, s[i]);
    if (p) memcpy(data + 1 + 6 * i, glyphs[p - chars], 5);
  }
  cmd(hi2c, 0xB0 | row);
  cmd(hi2c, 0x00);
  cmd(hi2c, 0x10);
  HAL_I2C_Master_Transmit(hi2c, SSD1306_I2C_ADDR, data, sizeof data, 50);
}
