from machine import Pin, I2C
import time
from bmp280 import BMP280

#crear bus (ID, pines, frecuencia)
i2c = I2C(0, scl=Pin(1), sda=Pin(0), freq=400000)

# Inicar sensor
sensor = BMP280(i2c)

while True:
    altitud = sensor.leer_altitud()
    print(f"Altitud relativa: {altitud:+.2f} m")
    time.sleep(0.3)