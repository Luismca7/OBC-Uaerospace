#OBC para medición de datos Uaerospace 2026

Datalogger en Raspberry pi pico y microPython que mide aceleración, velocidad angular, altitud relativa, y coordenadas de posición. Guarda los datos en una tarjeta microSD en formato CSV.

#Carpetas
CODIGOS: archivos en python para cada sensor/módudlo
PCB_kicad: Proyecto en kicad para diagrama y manufactura de PCB

#Conexiones
-MPU6050 y BMP280 (I2C, 0): SDA → GP0, SCL → GP1, VCC → 3V3
-Lector microSD (SPI, 1): SCK → GP10, MOSI → GP11, MISO → GP12, CS → GP13, VCC → VBUS (5V)
-Buzzer pasivo (PWM):GP14 y GP15

Nota: Para el BMP280 primero se debe guardar el archivo bmp280.py de la carpeta lib en la Rasp pi pico

#Función
1-Al encender, se calibran los sensores: se define el 0 en altitud relativa y se define la posición inicial en coordenadas
2-El buzzer marca estado de la OBC mediante códigos de sonido, si todo funciona o si hay algún sensor que no funciona.
3-Se registran los valores de aceleración, velocidad angular, altitud relativa, latitud y longitud en la memoria SD, con la marca de tiempo que indica el GPS
