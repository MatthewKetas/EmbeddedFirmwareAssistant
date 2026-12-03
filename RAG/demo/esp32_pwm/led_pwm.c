#include "driver/gpio.h"
#include "driver/ledc.h"
#include "esp_err.h"

/* Configure a 1 kHz, 50% duty-cycle LED PWM signal on an original ESP32. */
esp_err_t start_led_pwm(void)
{
    const ledc_timer_config_t timer = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .duty_resolution = LEDC_TIMER_10_BIT,
        .timer_num = LEDC_TIMER_0,
        .freq_hz = 1000,
        .clk_cfg = LEDC_AUTO_CLK,
    };

    esp_err_t result = ledc_timer_config(&timer);
    if (result != ESP_OK) {
        return result;
    }

    const ledc_channel_config_t channel = {
        .gpio_num = GPIO_NUM_34,
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = LEDC_CHANNEL_0,
        .intr_type = LEDC_INTR_DISABLE,
        .timer_sel = LEDC_TIMER_0,
        .duty = 512,
        .hpoint = 0,
    };

    return ledc_channel_config(&channel);
}
