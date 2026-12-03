// Coolant Sense v1 firmware (STM32F042F6P6).
//
// Reads the PowerBoard's T1 coolant NTC ratiometrically against the PowerBoard's own 5 V,
// the board's air NTC and the pump tach, and reports them over USB HID (see README
// "USB protocol"). The status report uses the byte layout of Aquacomputer's D5 Next
// status report, as documented by the Linux aquacomputer_d5next driver.
//
// Pins (see README):  PA4 T1 divider | PA3 PowerBoard-5V divider | PA1 air NTC
//                     PA2 TIM2_CH3 pump tach | PF0 LED | PB8/BOOT0 BOOT button
//                     PA11/PA12 USB (remapped from PA9/PA10, pins 17/18)
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "stm32f0xx.h"
#include "tusb.h"
#include "sense.h"

uint32_t SystemCoreClock = 8000000;   // CMSIS global; set to 48 MHz in clock_init

// ------------------------------------------------------------------ time
static volatile uint32_t g_ms;
void SysTick_Handler(void) { g_ms++; }
uint32_t tusb_time_millis_api(void) { return g_ms; }

static void delay_ms(uint32_t ms)
{
    uint32_t t0 = g_ms;
    while ((uint32_t)(g_ms - t0) < ms) {}
}

// ------------------------------------------------------------------ clocks
static void clock_init(void)
{
    FLASH->ACR = FLASH_ACR_PRFTBE | FLASH_ACR_LATENCY;           // 1 wait state for 48 MHz
    RCC->CR2 |= RCC_CR2_HSI48ON;
    while (!(RCC->CR2 & RCC_CR2_HSI48RDY)) {}
    RCC->CFGR = (RCC->CFGR & ~RCC_CFGR_SW) | RCC_CFGR_SW_HSI48;  // SYSCLK = HSI48
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_HSI48) {}
    RCC->CFGR3 &= ~RCC_CFGR3_USBSW;                              // USB clock = HSI48
    SystemCoreClock = 48000000;

    RCC->APB1ENR |= RCC_APB1ENR_CRSEN | RCC_APB1ENR_USBEN | RCC_APB1ENR_TIM2EN;
    RCC->APB2ENR |= RCC_APB2ENR_SYSCFGEN | RCC_APB2ENR_ADCEN;
    RCC->AHBENR |= RCC_AHBENR_GPIOAEN | RCC_AHBENR_GPIOBEN | RCC_AHBENR_GPIOFEN;

    // Trim HSI48 against USB start-of-frame (crystal-less USB)
    CRS->CFGR = (CRS->CFGR & ~CRS_CFGR_SYNCSRC) | CRS_CFGR_SYNCSRC_1;
    CRS->CR |= CRS_CR_AUTOTRIMEN | CRS_CR_CEN;

    // USB on pins 17/18 of the TSSOP-20: PA9/PA10 -> PA11/PA12
    SYSCFG->CFGR1 |= SYSCFG_CFGR1_PA11_PA12_RMP;

    SysTick_Config(48000);                                        // 1 ms
}

// ------------------------------------------------------------------ GPIO
#define MODE(pin, m) ((uint32_t)(m) << ((pin) * 2))
static void gpio_init(void)
{
    // PA0,1,3,4,5,6,7 analog; PA2 alternate function (TIM2_CH3) with pull-up
    GPIOA->MODER = (GPIOA->MODER & ~0xFFFFu) |
                   MODE(0, 3) | MODE(1, 3) | MODE(2, 2) | MODE(3, 3) |
                   MODE(4, 3) | MODE(5, 3) | MODE(6, 3) | MODE(7, 3);
    GPIOA->PUPDR = (GPIOA->PUPDR & ~MODE(2, 3)) | MODE(2, 1);
    GPIOA->AFR[0] = (GPIOA->AFR[0] & ~(0xFu << 8)) | (2u << 8);   // PA2 AF2 = TIM2_CH3
    // PB1 analog (unused), PB8 input (BOOT button, external 10k pull-down)
    GPIOB->MODER = (GPIOB->MODER & ~(MODE(1, 3) | MODE(8, 3))) | MODE(1, 3);
    // PF0 output (LED, active high), PF1 analog (unused)
    GPIOF->BRR = 1u << 0;
    GPIOF->MODER = (GPIOF->MODER & ~(MODE(0, 3) | MODE(1, 3))) | MODE(0, 1) | MODE(1, 3);
}

static inline void led(bool on)
{
    if (on) GPIOF->BSRR = 1u << 0;
    else    GPIOF->BRR = 1u << 0;
}

static inline bool boot_button(void) { return (GPIOB->IDR >> 8) & 1u; }

// ------------------------------------------------------------------ ADC
#define CH_NTC    1u
#define CH_V5     3u
#define CH_T1     4u
#define CH_VREF   17u
#define VREFINT_CAL (*(const uint16_t *)0x1FFFF7BAu)   // raw VREFINT at VDDA = 3.300 V

static void adc_init(void)
{
    ADC1->CFGR2 = ADC_CFGR2_CKMODE_1;           // ADC clock = PCLK/4 = 12 MHz
    if (ADC1->CR & ADC_CR_ADEN) {
        ADC1->CR |= ADC_CR_ADDIS;
        while (ADC1->CR & ADC_CR_ADEN) {}
    }
    ADC1->CR |= ADC_CR_ADCAL;
    while (ADC1->CR & ADC_CR_ADCAL) {}
    ADC1->ISR = ADC_ISR_ADRDY;
    ADC1->CR |= ADC_CR_ADEN;
    while (!(ADC1->ISR & ADC_ISR_ADRDY)) {}
    ADC1->SMPR = 7;                             // 239.5 cycles: high source impedance dividers
    ADC1_COMMON->CCR |= ADC_CCR_VREFEN;
}

static uint16_t adc_read(uint32_t ch)
{
    ADC1->CHSELR = 1u << ch;
    ADC1->CR |= ADC_CR_ADSTART;
    while (!(ADC1->ISR & ADC_ISR_EOC)) {}
    return (uint16_t)ADC1->DR;
}

// average of 64 conversions, as a float in raw counts
static float adc_avg(uint32_t ch)
{
    uint32_t sum = 0;
    for (int i = 0; i < 64; i++) sum += adc_read(ch);
    return (float)sum / 64.0f;
}

// ------------------------------------------------------------------ tach (TIM2_CH3 on PA2)
static volatile uint32_t tach_last, tach_sum, tach_cnt, tach_edge_ms;
static volatile bool tach_have;
static volatile uint16_t tach_edges, tach_glitches;   // diagnostics: every falling edge / ones under 1 ms

void TIM2_IRQHandler(void)
{
    if (TIM2->SR & TIM_SR_CC3IF) {
        uint32_t c = TIM2->CCR3;                // reading clears CC3IF
        uint32_t d = c - tach_last;
        tach_last = c;
        tach_edges++;
        if ((uint32_t)(g_ms - tach_edge_ms) > 2000u)
            tach_have = false;                  // first edge after the pump stopped: no interval yet
        if (tach_have && d < 1000u) tach_glitches++;
        if (tach_have && d >= 1000u) {          // ignore anything faster than 1 ms (glitches)
            tach_sum += d;
            tach_cnt++;
        }
        tach_have = true;
        tach_edge_ms = g_ms;
    }
    TIM2->SR = ~(TIM_SR_CC3IF | TIM_SR_CC3OF);  // rc_w0: writing 1 leaves the other flags alone
}

static void tach_init(void)
{
    TIM2->PSC = 47;                             // 1 MHz timebase
    TIM2->ARR = 0xFFFFFFFFu;
    TIM2->CCMR2 = TIM_CCMR2_CC3S_0 | (0xFu << 4);  // CC3 = input TI3, max input filter
    TIM2->CCER = TIM_CCER_CC3E | TIM_CCER_CC3P;     // capture on falling edge
    TIM2->DIER = TIM_DIER_CC3IE;
    TIM2->EGR = TIM_EGR_UG;
    TIM2->CR1 = TIM_CR1_CEN;
    NVIC_EnableIRQ(TIM2_IRQn);
}

// pump RPM over the last second; 2 tach pulses per revolution
static uint16_t tach_rpm(void)
{
    __disable_irq();
    uint32_t sum = tach_sum, cnt = tach_cnt, last = tach_edge_ms;
    tach_sum = 0;
    tach_cnt = 0;
    __enable_irq();
    if ((uint32_t)(g_ms - last) > 2000u || cnt == 0 || sum == 0) return 0;
    float rpm = 30.0e6f * (float)cnt / (float)sum;
    return rpm > 65000.0f ? 65000 : (uint16_t)(rpm + 0.5f);
}

// ------------------------------------------------------------------ maths
// natural log, good to ~1e-6 relative over the NTC range (no libm in this toolchain)
static float ln_f(float x)
{
    union { float f; uint32_t u; } v = {x};
    int e = (int)((v.u >> 23) & 0xFF) - 127;
    v.u = (v.u & 0x007FFFFFu) | 0x3F800000u;
    float m = v.f;
    if (m > 1.41421356f) { m *= 0.5f; e++; }
    float y = (m - 1.0f) / (m + 1.0f), y2 = y * y;
    float s = y * (2.0f + y2 * (2.0f / 3 + y2 * (2.0f / 5 + y2 * (2.0f / 7 + y2 * (2.0f / 9)))));
    return s + (float)e * 0.69314718f;
}

// Beta equation, R0 = 10k at 25 C
static float ntc_c(float r_ohm, float beta)
{
    return 1.0f / (1.0f / 298.15f + ln_f(r_ohm / 10000.0f) / beta) - 273.15f;
}

#define DIV_RATIO   0.5875f      // 470k / (330k + 470k), same for T1 and 5V-sense
#define DIV_LOAD    800000.0f    // our divider's load on the PowerBoard's T1 node
#define PB_PULLUP   10000.0f     // PowerBoard T1 pull-up to its 5 V (inferred from FanGuardian firmware)
#define PB_BETA     3950.0f      // PowerBoard coolant sensor (10k B3950)
#define AIR_BIAS    10000.0f     // R10, 3V3 -> PA1
#define AIR_BETA    3380.0f      // Murata NCP15XH103F03RC, B25/50

#define NA          0x7FFF       // "no data" for the driver

typedef struct {
    float vdda, v5, t1_c, air_c;
    bool pb_on, t1_ok, air_ok;
    uint16_t rpm;
    uint16_t raw_t1, raw_v5, raw_ntc, raw_vref;
} meas_t;

static meas_t m;

static void measure(void)
{
    float vref = adc_avg(CH_VREF);
    float t1 = adc_avg(CH_T1);
    float v5 = adc_avg(CH_V5);
    float ntc = adc_avg(CH_NTC);
    m.raw_vref = (uint16_t)vref; m.raw_t1 = (uint16_t)t1; m.raw_v5 = (uint16_t)v5; m.raw_ntc = (uint16_t)ntc;

    m.vdda = vref > 100.0f ? 3.3f * (float)VREFINT_CAL / vref : 3.3f;
    m.v5 = v5 / 4095.0f * m.vdda / DIV_RATIO;
    m.pb_on = m.v5 > 4.0f;

    // T1 is ratiometric: both dividers are nominally identical, so V_T1 / V5 = t1 / v5
    // (to within the 1 % resistor tolerance)
    m.t1_ok = false;
    if (m.pb_on) {
        float r = t1 / v5;
        if (r > 0.03f && r < 0.97f) {
            float rpar = PB_PULLUP * r / (1.0f - r);
            float g = 1.0f / rpar - 1.0f / DIV_LOAD;
            if (g > 0.0f) {
                m.t1_c = ntc_c(1.0f / g, PB_BETA);
                m.t1_ok = m.t1_c > -20.0f && m.t1_c < 120.0f;
            }
        }
    }

    // Air NTC: R10 from 3V3 (= VDDA, the ADC reference) to PA1, NTC to GND
    float ra = ntc / 4095.0f;
    m.air_ok = ra > 0.02f && ra < 0.98f;
    if (m.air_ok) {
        m.air_c = ntc_c(AIR_BIAS * ra / (1.0f - ra), AIR_BETA);
        m.air_ok = m.air_c > -20.0f && m.air_c < 120.0f;
    }

    m.rpm = tach_rpm();
}

// ------------------------------------------------------------------ status report
// D5 Next layout: offsets count the report ID as byte 0; the payload omits the ID.
static void put16(uint8_t *payload, uint16_t drv_off, uint16_t v)
{
    payload[drv_off - 1] = (uint8_t)(v >> 8);
    payload[drv_off] = (uint8_t)v;
}

static uint16_t centi(float x) { return x < 0 ? 0 : (uint16_t)(x * 100.0f + 0.5f); }

static void build_status(uint8_t *p)
{
    memset(p, 0, STATUS_LEN);
    const uint16_t *uid = (const uint16_t *)0x1FFFF7AC;
    put16(p, 0x03, uid[0]);                              // "serial number" (2 parts)
    put16(p, 0x05, uid[1]);
    put16(p, 0x0D, FW_VERSION);                          // firmware version
    put16(p, 0x37, 0);                                   // +12V voltage: not measured
    put16(p, 0x39, m.pb_on ? centi(m.v5) : 0);           // +5V voltage: PowerBoard 5 V
    put16(p, 0x57, m.t1_ok ? centi(m.t1_c) : NA);        // Coolant temp: T1
    put16(p, 0x3F, m.air_ok ? centi(m.air_c) : NA);      // Virtual sensor 1: air
    for (uint16_t off = 0x41; off <= 0x4D; off += 2)     // Virtual sensors 2-8: unused
        put16(p, off, NA);
    put16(p, 0x6C + 0x08, m.rpm);                        // Pump speed
}

// ------------------------------------------------------------------ bootloader entry
// The F04x can't jump to its ROM bootloader from user code, but boots into it when the
// first flash word is erased (AN2606 "empty check"). Erase page 0 from RAM, then reset.
// If power drops halfway, the chip simply keeps booting the bootloader.
__attribute__((section(".ramfunc"), noinline, long_call))
static void enter_bootloader(void)
{
    __disable_irq();
    USB->BCDR &= ~USB_BCDR_DPPU;                 // drop the D+ pull-up: host sees a disconnect
    for (volatile uint32_t i = 0; i < 200000; i++) {}
    FLASH->KEYR = 0x45670123u;
    FLASH->KEYR = 0xCDEF89ABu;
    while (FLASH->SR & FLASH_SR_BSY) {}
    FLASH->CR |= FLASH_CR_PER;
    FLASH->AR = 0x08000000u;
    FLASH->CR |= FLASH_CR_STRT;
    while (FLASH->SR & FLASH_SR_BSY) {}
    FLASH->CR &= ~FLASH_CR_PER;
    SCB->AIRCR = (0x5FAu << SCB_AIRCR_VECTKEY_Pos) | SCB_AIRCR_SYSRESETREQ_Msk;
    for (;;) {}
}

static volatile bool want_bootloader;

// ------------------------------------------------------------------ HID callbacks
uint16_t tud_hid_get_report_cb(uint8_t instance, uint8_t report_id, hid_report_type_t type,
                               uint8_t *buf, uint16_t reqlen)
{
    (void)instance;
    if (type == HID_REPORT_TYPE_FEATURE && report_id == REPORT_ID_DIAG && reqlen >= DIAG_LEN) {
        memset(buf, 0, DIAG_LEN);
        uint16_t w[] = {FW_VERSION, m.raw_vref, m.raw_t1, m.raw_v5, m.raw_ntc,
                        (uint16_t)(m.vdda * 1000.0f), (uint16_t)(m.v5 * 1000.0f),
                        m.t1_ok ? centi(m.t1_c) : NA, m.air_ok ? centi(m.air_c) : NA, m.rpm,
                        (uint16_t)(m.pb_on | m.t1_ok << 1 | m.air_ok << 2 | boot_button() << 3 |
                                   ((GPIOA->IDR >> 2) & 1u) << 4),
                        VREFINT_CAL, tach_edges, tach_glitches};
        for (unsigned i = 0; i < sizeof(w) / sizeof(w[0]); i++) {   // little-endian words
            buf[2 * i] = (uint8_t)w[i];
            buf[2 * i + 1] = (uint8_t)(w[i] >> 8);
        }
        return DIAG_LEN;
    }
    return 0;   // any other report stalls
}

void tud_hid_set_report_cb(uint8_t instance, uint8_t report_id, hid_report_type_t type,
                           uint8_t const *buf, uint16_t len)
{
    (void)instance;
    (void)type;
    // TinyUSB may or may not have stripped the report ID: accept "DFU!" anywhere in the first 5 bytes
    if (report_id == REPORT_ID_CMD || (len && buf[0] == REPORT_ID_CMD)) {
        for (uint16_t i = 0; i + 4 <= len && i <= 1; i++)
            if (memcmp(buf + i, "DFU!", 4) == 0) want_bootloader = true;
    }
}

// ------------------------------------------------------------------ main
static void iwdg_init(void)
{
    IWDG->KR = 0xCCCC;          // start
    IWDG->KR = 0x5555;          // unlock
    IWDG->PR = 4;               // /64 -> ~625 Hz from the 40 kHz LSI
    IWDG->RLR = 1250;           // ~2 s
    while (IWDG->SR) {}
    IWDG->KR = 0xAAAA;
}
static inline void iwdg_kick(void) { IWDG->KR = 0xAAAA; }

void USB_IRQHandler(void) { tud_int_handler(0); }

int main(void)
{
    clock_init();
    gpio_init();

    // The ROM bootloader may leave USB connected after "dfu-util ... :leave":
    // reset the USB block and hold D+ low briefly so the host re-enumerates cleanly.
    RCC->APB1RSTR |= RCC_APB1RSTR_USBRST;
    RCC->APB1RSTR &= ~RCC_APB1RSTR_USBRST;
    delay_ms(20);

    adc_init();
    tach_init();
    iwdg_init();
    tusb_rhport_init_t dev_init = {.role = TUSB_ROLE_DEVICE, .speed = TUSB_SPEED_AUTO};
    tusb_init(0, &dev_init);

    uint32_t next = g_ms + 200, btn_ms = 0;
    static uint8_t status[STATUS_LEN];

    for (;;) {
        iwdg_kick();
        tud_task();

        // BOOT button while running = enter the bootloader (held ~0.2 s)
        if (boot_button()) {
            if (!btn_ms) btn_ms = g_ms | 1;
            else if ((uint32_t)(g_ms - btn_ms) > 200u) want_bootloader = true;
        } else {
            btn_ms = 0;
        }
        if (want_bootloader) {
            led(true);
            enter_bootloader();
        }

        if ((int32_t)(g_ms - next) >= 0) {
            next += 1000;
            measure();
            if (tud_mounted() && !tud_suspended() && tud_hid_ready()) {
                build_status(status);
                tud_hid_report(REPORT_ID_STATUS, status, STATUS_LEN);
            }
        }

        // LED (fw v3): off when all is well and whenever the PC is off/suspended; it only lights for faults.
        //   fast blink 4 Hz  no PowerBoard 5 V while the PC runs (cable or 5 V wire off)
        //   slow blink 1 Hz  T1 coolant sensor reads nothing
        //   steady on        on-board air NTC faulty
        bool run = tud_mounted() && !tud_suspended();
        bool on;
        if (!run)              on = false;
        else if (!m.pb_on)     on = (g_ms / 125) & 1;
        else if (!m.t1_ok)     on = (g_ms / 500) & 1;
        else if (!m.air_ok)    on = true;
        else                   on = false;
        led(on);
    }
}
