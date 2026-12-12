from machine import Pin, SPI
import sdcard
import uos

#Declarar bus y pin chip select
spi = SPI(1,
          baudrate=1_000_000,  
          polarity=0,
          phase=0,
          sck=Pin(10),
          mosi=Pin(11),
          miso=Pin(12))

cs = Pin(13, Pin.OUT)

#Iniciar SD
sd = sdcard.SDCard(spi, cs)
vfs = uos.VfsFat(sd)
uos.mount(vfs, "/sd")

#Escribir un archivo de texto en la sd
with open("/sd/prueba.txt", "w") as archivo:
    archivo.write("Hola :p\n")
    archivo.write("Adios :p\n")

print("Archivo guardado correctamente.")

#Abrir archivo y validar que se guardó
with open("/sd/prueba.txt", "r") as archivo:
    contenido = archivo.read()
    print("\nContenido de la SD:")
    print(contenido)

#Ver lista de archivos
print("Archivos en /sd:", uos.listdir("/sd"))