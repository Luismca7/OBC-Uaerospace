import struct
import time

def _div(a, b):
    return a // b

class BMP180:
    def __init__(self, i2c, addr=0x77, oss=1):
        self.i2c = i2c
        self.addr = addr
        self.oss = oss                      

        # Verificar que el chip sea un BMP180 (registro 0xD0 = 0x55)
        chip_id = self.i2c.readfrom_mem(self.addr, 0xD0, 1)[0]
        if chip_id != 0x55:
            raise OSError("No es un BMP180 (ID=0x%02X, esperado 0x55)" % chip_id)

        # Calibración: 11 palabras de 16 bits BIG-endian desde 0xAA (22 bytes)
        calib = self.i2c.readfrom_mem(self.addr, 0xAA, 22)
        (self.AC1, self.AC2, self.AC3, self.AC4, self.AC5, self.AC6,
         self.B1, self.B2, self.MB, self.MC, self.MD) = struct.unpack('>hhhHHHhhhhh', calib)

        self._B5 = 0
        self._t_ts = -100000                # ms de la última lectura de temperatura
        self.presion_base = self.calibrar_cero()

    # --- lecturas crudas ---
    def _raw_temp(self):
        self.i2c.writeto_mem(self.addr, 0xF4, b'\x2E')
        time.sleep_ms(5)                    
        d = self.i2c.readfrom_mem(self.addr, 0xF6, 2)
        return (d[0] << 8) | d[1]

    def _raw_press(self):
        self.i2c.writeto_mem(self.addr, 0xF4, bytes([0x34 + (self.oss << 6)]))
        time.sleep_ms((5, 8, 14, 26)[self.oss])  
        d = self.i2c.readfrom_mem(self.addr, 0xF6, 3)
        return ((d[0] << 16) | (d[1] << 8) | d[2]) >> (8 - self.oss)

    def _calc_B5(self, UT):
        X1 = _div((UT - self.AC6) * self.AC5, 32768)
        X2 = _div(self.MC * 2048, X1 + self.MD)
        return X1 + X2

    def _update_temp(self, force=False):
        now = time.ticks_ms()
        if force or time.ticks_diff(now, self._t_ts) > 1000:
            self._B5 = self._calc_B5(self._raw_temp())
            self._t_ts = now

    # --- API pública misma que bmp280.py
    def leer_presion(self):
        self._update_temp()
        UP = self._raw_press()
        oss = self.oss
        B6 = self._B5 - 4000
        X1 = _div(self.B2 * _div(B6 * B6, 4096), 2048)
        X2 = _div(self.AC2 * B6, 2048)
        X3 = X1 + X2
        B3 = _div(((self.AC1 * 4 + X3) << oss) + 2, 4)
        X1 = _div(self.AC3 * B6, 8192)
        X2 = _div(self.B1 * _div(B6 * B6, 4096), 65536)
        X3 = _div(X1 + X2 + 2, 4)
        B4 = _div(self.AC4 * (X3 + 32768), 32768)
        B7 = (UP - B3) * (50000 >> oss)
        p = _div(B7 * 2, B4) if B7 < 0x80000000 else _div(B7, B4) * 2
        X1 = _div(p, 256)
        X1 = X1 * X1
        X1 = _div(X1 * 3038, 65536)
        X2 = _div(-7357 * p, 65536)
        p = p + _div(X1 + X2 + 3791, 16)
        return p / 100.0                                # hPa

    def calibrar_cero(self, muestras=20):
        self._update_temp(force=True)
        suma = 0.0
        for _ in range(muestras):
            suma += self.leer_presion()
            time.sleep(0.05)
        self.presion_base = suma / muestras
        return self.presion_base

    def leer_altitud(self):
        p = self.leer_presion()
        return 44330.0 * (1.0 - (p / self.presion_base) ** (1.0 / 5.255))
