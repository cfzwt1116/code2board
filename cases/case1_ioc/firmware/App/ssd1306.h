#ifndef SSD1306_H
#define SSD1306_H
#include "main.h"

void ssd1306_Init(I2C_HandleTypeDef *hi2c);
void ssd1306_Clear(I2C_HandleTypeDef *hi2c);
void ssd1306_WriteLine(I2C_HandleTypeDef *hi2c, uint8_t row, const char *s);

#endif
