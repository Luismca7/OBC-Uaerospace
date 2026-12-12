from machine import Pin, PWM
import time


buz_a = PWM(Pin(14), invert=True)
buz_b = PWM(Pin(15))

frecuencia = 2048
buz_a.freq(frecuencia)
buz_b.freq(frecuencia)

# Sonar al máximo
buz_a.duty_u16(32768)
buz_b.duty_u16(32768)
time.sleep(1)

# Silencio
buz_a.duty_u16(65535)
buz_b.duty_u16(0)

buz_a.deinit()
buz_b.deinit()