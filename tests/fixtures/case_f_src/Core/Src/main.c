/*
 * 案例 F：中断回调里调用 HAL_Delay（R6 应当报 high）
 * 现象：串口收到一次数据后整块板卡住。
 */

#include "main.h"

UART_HandleTypeDef huart1;
uint8_t rx_byte;

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart == &huart1)
    {
        HAL_GPIO_TogglePin(GPIOC, GPIO_PIN_13);
        HAL_Delay(10);
        HAL_UART_Receive_IT(&huart1, &rx_byte, 1);
    }
}
