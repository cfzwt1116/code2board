/* SHT30 温湿度传感器（I2C，ADDR 引脚接地时地址 0x44） */
#include "sht30.h"

#define SHT30_I2C_ADDR (0x44 << 1)

static uint8_t crc8(const uint8_t *p)
{
  uint8_t crc = 0xFF;
  for (unsigned i = 0; i < 2; ++i) {
    crc ^= p[i];
    for (unsigned j = 0; j < 8; ++j)
      crc = (uint8_t)((crc << 1) ^ ((crc & 0x80) ? 0x31 : 0));
  }
  return crc;
}

HAL_StatusTypeDef sht30_Read(I2C_HandleTypeDef *hi2c, float *t, float *h)
{
  uint8_t cmd[2] = {0x2C, 0x06}; /* 单次测量，高重复性 */
  uint8_t d[6];
  if (HAL_I2C_Master_Transmit(hi2c, SHT30_I2C_ADDR, cmd, 2, 50) != HAL_OK) return HAL_ERROR;
  HAL_Delay(20);
  if (HAL_I2C_Master_Receive(hi2c, SHT30_I2C_ADDR, d, 6, 50) != HAL_OK) return HAL_ERROR;
  if (crc8(d) != d[2] || crc8(d + 3) != d[5]) return HAL_ERROR;
  *t = -45.0f + 175.0f * (float)((d[0] << 8) | d[1]) / 65535.0f;
  *h = 100.0f * (float)((d[3] << 8) | d[4]) / 65535.0f;
  return HAL_OK;
}
