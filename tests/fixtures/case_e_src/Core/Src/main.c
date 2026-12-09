/*
 * 案例 E：回调里没有重新装载（R3 应当报 high）
 * 第一次能收到，第二次开始就没反应。
 */

#include "main.h"

UART_HandleTypeDef huart1;
uint8_t rx_byte;

void MX_USART1_UART_Init(void)
{
    huart1.Instance = USART1;
}

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart == &huart1)
    {
        HAL_GPIO_TogglePin(GPIOC, GPIO_PIN_13);
    }
}

int main(void)
{
    HAL_Init();
    MX_USART1_UART_Init();
    HAL_UART_Receive_IT(&huart1, &rx_byte, 1);

    while (1)
    {
    }
}
