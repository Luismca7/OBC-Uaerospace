from machine import Pin, I2C
import time
import struct

#Declarar bus para sensor (ID, pines, frecuencia)
i2c = I2C(0, scl=Pin(1), sda=Pin(0), freq=400000)
MPU_ADDR = 0x68

#Iniciar sensor
i2c.writeto_mem(MPU_ADDR, 0x6B, b'\x00')
time.sleep(0.1)

#Calibración
print("Calibrando sensor")
muestras = 100
sumas = [0, 0, 0, 0, 0, 0] # [ax, ay, az, gx, gy, gz]

for _ in range(muestras):
    datos = i2c.readfrom_mem(MPU_ADDR, 0x3B, 14)
    ax, ay, az, temp, gx, gy, gz = struct.unpack('>7h', datos)
    
    sumas[0] += ax
    sumas[1] += ay
    sumas[2] += az
    sumas[3] += gx
    sumas[4] += gy
    sumas[5] += gz
    time.sleep(0.01)

# Offset de cada eje
off_ax = sumas[0] / muestras
off_ay = sumas[1] / muestras
off_az = (sumas[2] / muestras) - 16384.0
off_gx = sumas[3] / muestras
off_gy = sumas[4] / muestras
off_gz = sumas[5] / muestras

print("Calibración lista\n")

#Lecturas en bucle
while True:
    # Lectura de datos (14 bytes, 2 por dato)
    datos = i2c.readfrom_mem(MPU_ADDR, 0x3B, 14)
    ax, ay, az, _, gx, gy, gz = struct.unpack('>7h', datos)
    
    #aceleración en m/s^2
    ax_ms2 = ((ax - off_ax) / 16384.0) * 9.81
    ay_ms2 = ((ay - off_ay) / 16384.0) * 9.81
    az_ms2 = ((az - off_az) / 16384.0) * 9.81
    
    #velocidad angular en °/s
    gx_dps = (gx - off_gx) / 131.0
    gy_dps = (gy - off_gy) / 131.0
    gz_dps = (gz - off_gz) / 131.0
    
    print(f"Aceleración (m/s^2): x={ax_ms2:6.2f}  y={ay_ms2:6.2f}  z={az_ms2:6.2f} | "
          f"Vel angular (°/s): x={gx_dps:6.2f} y={gy_dps:6.2f}  z={gz_dps:6.2f}")
    
    time.sleep(0.2)