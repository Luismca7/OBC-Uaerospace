import struct
import time

class BMP280:
    def __init__(self, i2c, addr=0x76):
        self.i2c = i2c
        self.addr = addr
        
        # Leer constantes de calibración de fábrica
        calib = self.i2c.readfrom_mem(self.addr, 0x88, 24)
        (self.dig_T1, self.dig_T2, self.dig_T3,
         self.dig_P1, self.dig_P2, self.dig_P3, self.dig_P4, self.dig_P5,
         self.dig_P6, self.dig_P7, self.dig_P8, self.dig_P9) = struct.unpack('<HhhHhhhhhhhh', calib)
        
        # Activar sensor en modo Normal
        self.i2c.writeto_mem(self.addr, 0xF4, b'\x27')
        time.sleep(0.1)
        
        # Fijar el cero inicial automáticamente al encender
        self.presion_base = self.calibrar_cero()

    def leer_presion(self):
        datos = self.i2c.readfrom_mem(self.addr, 0xF7, 6)
        adc_P = (datos[0] << 12) | (datos[1] << 4) | (datos[2] >> 4)
        adc_T = (datos[3] << 12) | (datos[4] << 4) | (datos[5] >> 4)
        
        var1 = (adc_T / 16384.0 - self.dig_T1 / 1024.0) * self.dig_T2
        var2 = ((adc_T / 131072.0 - self.dig_T1 / 8192.0) ** 2) * self.dig_T3
        t_fine = var1 + var2
        
        var1 = (t_fine / 2.0) - 64000.0
        var2 = var1 * var1 * self.dig_P6 / 32768.0
        var2 = var2 + var1 * self.dig_P5 * 2.0
        var2 = (var2 / 4.0) + (self.dig_P4 * 65536.0)
        var1 = (self.dig_P3 * var1 * var1 / 524288.0 + self.dig_P2 * var1) / 524288.0
        var1 = (1.0 + var1 / 32768.0) * self.dig_P1
        
        if var1 == 0:
            return 0.0
            
        p = 1048576.0 - adc_P
        p = (p - (var2 / 4096.0)) * 6250.0 / var1
        var1 = self.dig_P9 * p * p / 2147483648.0
        var2 = p * self.dig_P8 / 32768.0
        return (p + (var1 + var2 + self.dig_P7) / 16.0) / 100.0

    def calibrar_cero(self, muestras=20):
        suma = 0.0
        for _ in range(muestras):
            suma += self.leer_presion()
            time.sleep(0.05)
        self.presion_base = suma / muestras
        return self.presion_base

    def leer_altitud(self):
        p = self.leer_presion()
        return 44330.0 * (1.0 - (p / self.presion_base) ** (1.0 / 5.255))