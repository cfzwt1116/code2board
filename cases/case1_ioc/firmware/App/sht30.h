#ifndef SHT30_H
#define SHT30_H
#include "main.h"

HAL_StatusTypeDef sht30_Read(I2C_HandleTypeDef *hi2c, float *t, float *h);

#endif
