/*
 * 案例 D：接收调用被注释掉（R2 应当报 high）
 * 这是把 uartb 工程里最关键的一行注释掉后的最小复现。
 */

#include "main.h"

UART_HandleTypeDef huart1;
uint8_t rx_byte;

void MX_USART1_UART_Init(void)
{
    huart1.Instance = USART1;
    huart1.Init.BaudRate = 115200;
}

int main(void)
{
    HAL_Init();
    MX_USART1_UART_Init();

    // HAL_UART_Receive_IT(&huart1, &rx_byte, 1);   // 被注释掉了

    while (1)
    {
    }
}
