from machine import Pin, I2C
import time

i2c=I2C(0, sda=Pin(0),scl=Pin(1), freq=100000)
address=i2c.scan()

if 0x10 in address:
    print(hex(address[0]))
    print("GPS conectado")
else:
    print("No GPS")
    
def convertir(valor, n):
    grados=int(valor[0:n])
    minutos=float(valor[n:])
    return grados + minutos/60

buffer=b""
while True:
    data=i2c.readfrom(address[0],70)
    limpio=data.replace(b"\n", b"")
    buffer=buffer + limpio
    partes=buffer.split(b"\r")
    for linea in partes[:-1]:
        if linea.startswith(b"$GNGGA"):
            texto=linea.decode()
            campos=texto.split(",")
            hora = (int(campos[1][0:2]) - 6) % 24
            minutos = campos[1][2:4]
            segundos = campos[1][4:6]
            print("Local time {}:{}:{}".format(hora, minutos, segundos))
            latitud=convertir(campos[2],2)
            if campos[3] =="S":
                latitud=-latitud
            print("Latitude", campos[2])
            print("North/South", campos[3])
            longitud=convertir(campos[4],3)
            if campos[5]=="W":
                longitud=-longitud
            print("Longitude", campos[4])
            print("East/West", campos[5])
            print("Signal quality", campos[6])
            print("Num of satelites", campos[7])
            print("Altitude (m)", campos[9])
            print("Coordinates: {:.5f}, {:.5f}".format(latitud, longitud))
            print()
    buffer=partes[-1]
    time.sleep_ms(100)