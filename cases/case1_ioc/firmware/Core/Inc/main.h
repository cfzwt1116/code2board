/* 手写样例：结构与 CubeMX 生成的 main.h 一致，正式提交前替换为实际生成的工程 */
#ifndef __MAIN_H
#define __MAIN_H

#include "stm32f1xx_hal.h"

void Error_Handler(void);

#define LED_Pin GPIO_PIN_13
#define LED_GPIO_Port GPIOC
#define KEY_Pin GPIO_PIN_12
#define KEY_GPIO_Port GPIOB

#endif /* __MAIN_H */
