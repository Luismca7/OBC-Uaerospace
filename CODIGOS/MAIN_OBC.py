# OBC Uaerospace - Raspberry Pi Pico W / MicroPython
# Alimentacion prevista: DC-DC 5.0 V -> VSYS (39) y microSD.
# Sensores: 3V3 OUT. Ajustar segun bateria y regulador.
from machine import Pin, I2C, SPI, PWM
from bmp280 import BMP280
import struct, time, os, sdcard

FRECUENCIA_HZ = 5 
PERIODO_MS = 1000 // FRECUENCIA_HZ
MPU = 0x68
GPS = 0x10
BMP = 0x76
# Buzzer pasivo compatible con PWM diferencial. false=deshabilitado, true=habilitado.
SONIDO = True

# Codigos sonoros propuestos*: inicio, MPU, BMP, GPS, SD, fix, general. 
PATRONES = {"inicio": (1000,), "mpu": (150,)*2,
            "bmp": (150,)*3, "gps": (150,)*4,
            "sd": (150,)*5, "fix": (400,)*2,
            "general": (2000,)}

buz_a = PWM(Pin(14), freq=2048, duty_u16=65535, invert=True)
buz_b = PWM(Pin(15), freq=2048, duty_u16=0)
def sonido(on):
    buz_a.duty_u16(32768 if on else 65535)
    buz_b.duty_u16(32768 if on else 0)
def apagar_buzzer():
    sonido(False)
    buz_a.deinit()
    buz_b.deinit()
    Pin(14, Pin.OUT, value=0)
    Pin(15, Pin.OUT, value=0)

# Avisos no bloqueantes durante el registro. Propuesto*
cola = []
sonando = False
limite = None

def aviso(nombre):
    print("Estado:", nombre)
    if not SONIDO:
        return
    if len(cola) >= 10:
        return
    for ms in PATRONES.get(nombre, PATRONES["general"]):
        cola.extend((ms, -150))

def actualizar_buzzer():
    global sonando, limite
    ahora = time.ticks_ms()
    if limite is not None and time.ticks_diff(ahora, limite) < 0:
        return
    if sonando:
        sonido(False)
        sonando = False
    limite = None
    if cola:
        ms = cola.pop(0)
        sonando = ms > 0
        sonido(sonando)
        limite = time.ticks_add(ahora, abs(ms))

def terminar_avisos():
    while cola or limite is not None:
        actualizar_buzzer()
        time.sleep_ms(10)

# MPU6050.
offsets = [0.0]*6

def leer_crudo(i2c):
    ax, ay, az, _, gx, gy, gz = struct.unpack(
        ">7h", i2c.readfrom_mem(MPU, 0x3B, 14))
    return ax, ay, az, gx, gy, gz

def iniciar_mpu(i2c):
    global offsets
    i2c.writeto_mem(MPU, 0x6B, b"\x00")
    i2c.writeto_mem(MPU, 0x1B, b"\x00")
    i2c.writeto_mem(MPU, 0x1C, b"\x00")
    time.sleep_ms(100)
    print("Calibrando MPU: mantener horizontal e inmovil")
    sumas = [0]*6
    for _ in range(100):
        for j, v in enumerate(leer_crudo(i2c)):
            sumas[j] += v
        time.sleep_ms(10)
    offsets = [s/100 for s in sumas]
    offsets[2] -= 16384.0
    print("Offsets:", offsets)

def leer_mpu(i2c):
    v = leer_crudo(i2c)
    return tuple((v[j]-offsets[j]) * (9.81/16384 if j<3 else 1/131)
                 for j in range(6))

# GPS: GGA, UTC, checksum y ultima posicion valida.
buffer = b""
gps_datos = ("", "", "")
origen = None

def coordenada(valor, hemisferio):
    x = float(valor)
    g = int(x/100)
    m = x-g*100
    if not 0 <= m < 60 or hemisferio not in ("N","S","E","W"):
        raise ValueError("Coordenada invalida")
    return (g+m/60)*(-1 if hemisferio in ("S","W") else 1)

def leer_gps(i2c):
    global buffer, gps_datos, origen
    buffer += i2c.readfrom(GPS, 70).replace(b"\xff", b"").replace(b"\x00", b"").replace(b"\n", b"")
    while b"\r" in buffer:
        linea, buffer = buffer.split(b"\r", 1)
        if not linea.startswith((b"$GNGGA", b"$GPGGA")):
            continue
        try:
            cuerpo, suma = linea[1:].split(b"*", 1)
            check = 0
            for b in cuerpo:
                check ^= b
            if len(suma) != 2 or check != int(suma, 16):
                continue
            c = cuerpo.decode().split(",")
            fix = int(c[6] or 0)
            lat, lon = gps_datos[1:3]
            if fix > 0:
                if c[3] not in ("N", "S") or c[5] not in ("E", "W"):
                    continue
                lat = coordenada(c[2], c[3])
                lon = coordenada(c[4], c[5])
                if abs(lat)>90 or abs(lon)>180:
                    raise ValueError("Coordenada fuera de rango")
                if origen is None:
                    origen = (lat, lon)
                    print("Posicion inicial:", origen)
                    aviso("fix")
            gps_datos = (c[1], lat, lon)
        except (ValueError, IndexError, OverflowError):
            continue
    if len(buffer)>512:
        buffer = b""

# Registro CSV: nunca sobrescribir vuelos anteriores.
def crear_archivo():
    nombres = os.listdir("/sd")
    n = 1
    while "vuelo_%03d.csv" % n in nombres:
        n += 1
    nombre = "/sd/vuelo_%03d.csv" % n
    f = open(nombre, "w")
    try:
        # Unidades: Tiempo (s), UTC (hhmmss), Altitud (m).
        # Latitud y Longitud (grados decimales).
        # Ax, Ay, Az (m/s²); Gx, Gy, Gz (grados/s).
        f.write("Tiempo,UTC,Altitud,Latitud,Longitud,Ax,Ay,Az,Gx,Gy,Gz\n")
        f.flush()
    except Exception:
        f.close()
        raise
    print(nombre)
    return f

# Programa principal
archivo = None
montada = False
etapa = "general"
fallas = set()

def estado(modulo, ok):
    if ok:
        fallas.discard(modulo)
    elif modulo not in fallas:
        fallas.add(modulo)
        aviso(modulo)

try:
    i2c = I2C(0, sda=Pin(0), scl=Pin(1), freq=100000)
    spi = SPI(1, baudrate=1000000, polarity=0, phase=0,
              sck=Pin(10), mosi=Pin(11), miso=Pin(12))
    cs = Pin(13, Pin.OUT, value=1)
    print("I2C:", [hex(a) for a in i2c.scan()])
    etapa = "mpu"
    iniciar_mpu(i2c)
    etapa = "bmp"
    if i2c.readfrom_mem(BMP, 0xD0, 1)[0] != 0x58:
        raise OSError("ID barometro incorrecto")
    barometro = BMP280(i2c, addr=BMP)
    if not 300 <= barometro.presion_base <= 1100:
        raise ValueError("Presion base invalida")
    etapa = "gps"
    if GPS not in i2c.scan():
        raise OSError("GPS no detectado")
    etapa = "sd"
    sd = sdcard.SDCard(spi, cs)
    os.mount(os.VfsFat(sd), "/sd")
    montada = True
    archivo = crear_archivo()
    aviso("inicio")
    inicio = time.ticks_ms()
    proxima = inicio
    proximo_gps = inicio
    ultimo_flush = inicio
    while True:
        etapa = "general"
        actualizar_buzzer()
        ahora = time.ticks_ms()
        if time.ticks_diff(ahora, proximo_gps)>=0:
            proximo_gps = time.ticks_add(ahora, 50)
            try:
                leer_gps(i2c)
                estado("gps", True)
            except OSError as e:
                print("GPS:", e)
                estado("gps", False)
        ahora = time.ticks_ms()
        if time.ticks_diff(ahora, proxima)>=0:
            proxima = time.ticks_add(proxima, PERIODO_MS)
            if time.ticks_diff(ahora, proxima)>=0:
                proxima = time.ticks_add(ahora, PERIODO_MS)
            try:
                imu = ["%.3f" % v for v in leer_mpu(i2c)]
                estado("mpu", True)
            except (OSError, struct.error) as e:
                print("MPU:", e)
                imu = [""]*6
                estado("mpu", False)
            try:
                alt = "%.2f" % barometro.leer_altitud()
                estado("bmp", True)
            except (OSError, ValueError, ZeroDivisionError) as e:
                print("BMP:", e)
                alt = ""
                estado("bmp", False)
            utc, lat, lon = gps_datos
            lat = "%.6f" % lat if lat != "" else ""
            lon = "%.6f" % lon if lon != "" else ""
            fila = ["%.3f" % (time.ticks_diff(ahora,inicio)/1000),
                    utc, alt, lat, lon] + imu
            texto = ",".join(str(v) for v in fila)
            etapa = "sd"
            archivo.write(texto+"\n")
            if time.ticks_diff(ahora, ultimo_flush)>=1000:
                archivo.flush()
                ultimo_flush = ahora
            print(texto)
        time.sleep_ms(5)
except KeyboardInterrupt:
    print("Registro detenido")
except Exception as e:
    print("Error fatal:", etapa, e)
    cola.clear()
    sonido(False)
    sonando = False
    limite = None
    aviso(etapa)
    terminar_avisos()
finally:
    try:
        apagar_buzzer()
    finally:
        try:
            if archivo is not None:
                archivo.close()
        finally:
            if montada:
                os.umount("/sd")
    print("OBC detenido")
