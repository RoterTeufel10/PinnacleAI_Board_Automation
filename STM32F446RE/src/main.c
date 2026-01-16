#include "stm32f4xx_hal.h"

FMPI2C_HandleTypeDef hfmpi2c1;

void FMPI2C1_Init(void)
{
    GPIO_InitTypeDef GPIO_InitStruct = {0};

    /* Enable clocks */
    __HAL_RCC_GPIOB_CLK_ENABLE();
    __HAL_RCC_FMPI2C1_CLK_ENABLE();   // ❌ Not defined on STM32F407

    /* PB8 -> FMPI2C1_SCL
       PB9 -> FMPI2C1_SDA */
    GPIO_InitStruct.Pin = GPIO_PIN_8 | GPIO_PIN_9;
    GPIO_InitStruct.Mode = GPIO_MODE_AF_OD;
    GPIO_InitStruct.Pull = GPIO_PULLUP;
    GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_VERY_HIGH;
    GPIO_InitStruct.Alternate = GPIO_AF4_FMPI2C1; // ❌ Not on STM32F407
    HAL_GPIO_Init(GPIOB, &GPIO_InitStruct);

    hfmpi2c1.Instance = FMPI2C1;
    hfmpi2c1.Init.Timing = 0x00C0216C;
    hfmpi2c1.Init.AddressingMode = FMPI2C_ADDRESSINGMODE_7BIT;
    hfmpi2c1.Init.DualAddressMode = FMPI2C_DUALADDRESS_DISABLE;
    hfmpi2c1.Init.OwnAddress1 = 0;
    hfmpi2c1.Init.GeneralCallMode = FMPI2C_GENERALCALL_DISABLE;
    hfmpi2c1.Init.NoStretchMode = FMPI2C_NOSTRETCH_DISABLE;

    HAL_FMPI2C_Init(&hfmpi2c1);
}

int main(void)
{
    HAL_Init();

    FMPI2C1_Init();

    while (1)
    {
        __NOP();
    }
}

