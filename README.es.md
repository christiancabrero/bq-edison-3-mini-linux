<p align="center">
  <a href="README.md">English</a> |
  <strong>Español</strong> |
  <a href="README.fr.md">Français</a> |
  <a href="README.ja.md">日本語</a> |
  <a href="README.zh.md">中文 (简体)</a>
</p>

# bq Edison 3 Mini — Suite de Post-Instalación Linux (antiX y Debian + IceWM)

[![Hardware](https://img.shields.io/badge/Hardware-bq%20Edison%203%20Mini%20(Bay%20Trail)-0284c7?style=flat-square)](#matriz-de-compatibilidad-hardware-verificada)
[![Distro](https://img.shields.io/badge/Distro-antiX%20%7C%20Debian%20%2B%20IceWM-22c55e?style=flat-square)](#instalación-rápida)
[![Kernel](https://img.shields.io/badge/Kernel%20Linux%20Actual-6.x%20Rock--Solid-f59e0b?style=flat-square)](#por-qué-se-usa-un-kernel-linux-6x-actual)
[![i18n](https://img.shields.io/badge/Idiomas-EN%20%7C%20ES%20%7C%20FR%20%7C%20JA%20%7C%20ZH-8b5cf6?style=flat-square)](#soporte-multiidioma-i18n)
[![Licencia: MIT](https://img.shields.io/badge/Licencia-MIT-64748b?style=flat-square)](LICENSE)

> **Script de post-instalación específico para la tablet _bq Edison 3 Mini_ (Intel Atom Z3735F Bay Trail, UEFI 64 bits, 1 GB RAM, 16 GB eMMC) en antiX Linux y sistemas Debian con IceWM. Diseñado específicamente para resolver de forma definitiva (*rock-solid*) los problemas de _panel táctil (Goodix GT9271)_, _giroscopio/acelerómetro (INVN6500)_ y _Wi-Fi (Realtek RTL8723BS)_ aprovechando un kernel Linux 6.x actual.**

---

## Qué problemas resuelve en la bq Edison 3 Mini

Instalar Linux en una **bq Edison 3 Mini** suele chocar con tres fallos críticos de hardware comunes en prácticamente todas las distribuciones:

1. **Bloqueos y congelación del panel táctil (`Goodix GT9271`):** La BIOS expone un dispositivo fantasma FocalTech (`FTSC1000:00`) mientras oculta el Goodix (`GDIX1001`), y el controlador hardware Bay Trail `i2c_designware` (`80860F41:03`) pierde comunicación tras pocos toques con `-121` / `lost arbitration` / `controller timed out (-110)`. **Corregido de raíz** moviendo `GDIX1001` al driver oficial **`i2c-gpio` (`LOON0005`)** del kernel actual mediante tabla ACPI SSDT (`500/500` lecturas en estrés y más de `2.600` interrupciones táctiles reales con **0 errores**).
2. **Giroscopio invertido y cierres al rotar pantalla (`INVN6500` / MPU6050):** Linux arranca rotado en vertical, interpreta invertidos los ejes del acelerómetro y al ejecutar `xrandr --rotate` el escritorio `zzzFM` sufre un *segfault* haciendo desaparecer los iconos y mostrando el fondo por defecto. **Corregido de raíz** con calibración 4 ejes en `iio-sensor-proxy`, pantalla de transición animada durante el giro, reinicio limpio de `zzzFM` + `Conky` y fondos adaptados a la altura en vertical (`Zoom` / `--bg-fill`).
3. **Cortes de Wi-Fi (`Realtek RTL8723BS`) y caídas por bajo voltaje:** Los estados C-state profundos de Bay Trail y las caídas de voltaje de batería (< 15 % / < 3,60 V) provocan cortes del chip `r8723bs` y bloqueos I2C. **Corregido de raíz** fijando `intel_idle.max_cstate=1 processor.max_cstate=1`, monitorización real con ConnMan + `/proc/net/wireless` y avisos automáticos en pantalla cuando la batería baja del 15 % y 10 %.

### ¿Por qué se usa un Kernel Linux 6.x actual?

Todo el conjunto está verificado sobre un **kernel Linux 6.x moderno** (`6.6.139-antix.1-amd64-smp` / base Debian 13 Trixie) para lograr una **estabilidad *rock-solid*** sin ningún módulo externo fuera del árbol del kernel:
- Soporte nativo del identificador ACPI **`LOON0005`** en `i2c-gpio.ko` (permite la solución definitiva del táctil directamente desde GRUB sin parches de kernel).
- Drivers maduros en mainline para **`goodix_ts`**, Wi-Fi SDIO **`r8723bs`**, audio SOF **`sof-audio-acpi-intel-byt` + `rt5640`**, IMU **`inv-mpu6050-i2c`** y gestión energética **`axp288`**.
- Eventos nativos **`REL_WHEEL_HI_RES`** para un desplazamiento táctil de 2 dedos ultra suave.

> **ISO Live lista para arrancar disponible:** ¿Quieres probarlo o instalarlo todo listo de fábrica (tema táctil `EdisonTouch`, Bluetooth, cámara frontal OV2680, App de Cámara y wallpapers orientativos)? Visita el repositorio hermano **[christiancabrero/antix-touch](https://github.com/christiancabrero/antix-touch)**.

---

## Matriz de Compatibilidad Hardware Verificada

> **Aviso importante:** Las tablas ACPI, pines GPIO (`INT33FC:00/01/02`), IRQ `0x44` y matriz del giroscopio son **específicos de la bq Edison 3 Mini**. No apliques `acpi/ssdt_goodix_i2cgpio.dsl` en otra tablet sin comprobar antes su DSDT.

| Componente | Hardware / Chipset | ACPI / Bus / Driver Linux 6.x | Estado | Detalles verificados |
| :--- | :--- | :--- | :---: | :--- |
| **SoC / CPU** | Intel Atom Z3735F (Bay Trail, 4C @ 1,33–1,83 GHz) | `x86_64` UEFI 64 bits | ✅ Verificado | `intel_idle.max_cstate=1 processor.max_cstate=1` evita cuelgues Bay Trail |
| **RAM / Swap** | 1 GB DDR3L (867 MiB útiles) | `zram` (`lz4`) | ✅ Verificado | ~200–250 MiB en reposo con IceWM + Conky + OSD |
| **GPU / Pantalla** | Intel HD Graphics Gen7 8" IPS 800×1280 | `i915` (`DSI-1`) | ✅ Verificado | Horizontal nativo desde el ms 0 (`10-edison-display.conf`); Cairo para GTK4/WebKitGTK |
| **Panel táctil** | **Goodix GT9271** (`ID 9271`, fw `1040`, 10 puntos) | `GDIX1001` @ `0x14` vía **`i2c-gpio` (`LOON0005`)** en `GPO0` pines 84/85, `GPO1:26` RST, `GPO2:3` IRQ 68 | ✅ Verificado | **Estabilidad *rock-solid*** (`500/500` lecturas en estrés, 0 errores); sustituye a `80860F41:03` |
| **Giroscopio / Acel.** | InvenSense MPU6050 / `INVN6500` 6 ejes | `inv-mpu6050-i2c` + `iio-sensor-proxy` | ✅ Verificado | Autorrotación calibrada en 4 orientaciones + pantalla de transición al girar |
| **Wi-Fi** | Realtek RTL8723BS SDIO (802.11n) | `r8723bs` (`wlan0`) | ✅ Verificado | Conexión estable, icono blanco en barra con 4 segmentos en arco (atenuado sin señal/ping) y widget Conky |
| **Bluetooth** | **Realtek RTL8723BS** (`OBDA8723` en `/dev/ttyS1`) | `rtk_hciattach` (`-O0`, 3 Mbps H5) + firmware oficial `linux-firmware` (`rtl8723bs_fw.bin`) + BlueZ | ✅ Verificado | Escaneo y emparejamiento en `hci0` con **0 cortes de Wi-Fi** (sin alterar `GPO1:24/25`) |
| **Audio** | Intel Bay Trail-CR SOF + Realtek ALC5640 | `sof-audio-acpi-intel-byt` + `bytcr_rt5640` + PipeWire + regla anti-suspend WirePlumber | ✅ Verificado | Enrutado automático a altavoces internos; sin petardazo eléctrico al despertar el DAC |
| **Botones físicos** | Subir/Bajar volumen (`115`/`114`), Encendido | `gpio-keys` (`INTCFD9:00`) + `axp20x-pek` | ✅ Verificado | Escucha `evdev` directa en `edison-power-osd.py` con pill animada y sonido suave de baja frecuencia (físico y táctil) |
| **PMIC / Batería** | X-Powers **AXP288** (`INT33F4:00` @ `0x34`) | `axp288_fuel_gauge`, `axp288_charger`, `axp288_adc` | ✅ Verificado | Indicador `%` solo texto en barra igual al tamaño del reloj, `V`/`mA`, pills de carga y avisos por bajo voltaje |
| **Almacenamiento / OTG** | 16 GB eMMC + MicroSD + Micro-USB OTG | `mmcblk` + `udevil`/`devmon` (`exfatprogs`, `ntfs-3g`) | ✅ Verificado | Montaje automático para FAT32, exFAT, NTFS y ext4 |
| **Cámaras** | **Frontal `OV2680`** (2 MP @ `I2C2:0x36`, Intel **AtomISP2400** `8086:0F38`) + Cámara trasera 5 MP **`OV5648`** (`I2C3 @ 0x36`, `CsiPort=1`, 2 carriles, driver GPL-2.0 `ov5648_edison.ko`) + frontal 2 MP **`OV2680`** (`I2C2 @ 0x36`)| `staging/atomisp` + `ov2680` + `acpi/ssdt_edison_cam.dsl` + `shisp_2400b0_v21.bin` / `uvcvideo` | ✅ Frontal y USB / ✅ **Dual MIPI** | **Cámara frontal OV2680 verificada** (fotos y vídeo MP4 desde `edison-camera-app.py` con vista previa, botón de cambio y miniatura de galería) + **webcams USB OTG plug-and-play**; sensor trasero MIPI aún sin respuesta en I2C2 |
| **Táctil fantasma** | Entrada BIOS `FTSC1000:00` | Blacklist `i2c_hid_acpi` / `i2c_hid` | ✅ Neutralizado | Evita colisiones de bus, IRQ y pin reset con Goodix GT9271 |

---

## Capturas de pantalla

![Escritorio horizontal con accesos táctiles y widget Conky](docs/screenshots/01-desktop-landscape.png)
*Figura 1 — Escritorio horizontal nativo 1280×800 en antiX + IceWM con accesos táctiles, indicador `%` en barra de tareas y widget Conky de Batería, Wi-Fi y Sistema.*

![Escritorio vertical tras autorrotación automática](docs/screenshots/02-desktop-portrait.png)
*Figura 2 — Modo vertical 800×1280 tras giro automático por giroscopio: iconos, alineación de Conky y gestos táctiles intactos sin cierres de escritorio.*

![Pantalla de transición animada durante el giro](docs/screenshots/03-rotate-overlay.png)
*Figura 3 — Pantalla animada de giro (`edison-rotate-overlay.py`) que oculta suavemente la actualización de `xrandr` y el escritorio al cambiar de orientación.*

![Menú de ajustes táctiles e idioma](docs/screenshots/04-touch-settings.png)
*Figura 4 — Ajustes Táctiles e Idioma (`edison-touch-settings.sh`) para alternar con un toque entre scroll suave Natural/Normal y los 5 idiomas (EN, ES, FR, ZH, JA).*

![Teclado flotante oscuro EdisonTouch](docs/screenshots/05-floating-keyboard.png)
*Figura 5 — Teclado táctil `EdisonTouch` sobre Onboard con modo fijado abajo, transparente a ancho completo, flotante centrado y en las 4 esquinas.*

![Pill animada de cargador conectado](docs/screenshots/06-power-osd-pill.png)
*Figura 6 — Pill animada GTK3/Cairo al conectar o desconectar el cargador con porcentaje y voltaje real del PMIC AXP288.*

![Pill de volumen con botones físicos](docs/screenshots/07-volume-osd-pill.png)
*Figura 7 — Pill de volumen accionada por los botones físicos de subir/bajar volumen (`gpio-keys`) sobre PipeWire.*

![Aviso automático por bajo voltaje de batería](docs/screenshots/08-low-battery-warning.png)
*Figura 8 — Aviso automático en pantalla por debajo del 15 % (≤ 3,60 V) alertando sobre posible inestabilidad en táctil o Wi-Fi por caída de voltaje.*

![Pantalla HD de carga con tablet apagada](docs/screenshots/09-charge-mode-active.png)
*Figura 9 — Animación opcional HD de carga previa al arranque en framebuffer al enchufar el cargador con la tablet apagada.*

![Pantalla en reposo de carga apagada](docs/screenshots/10-charge-mode-idle.png)
*Figura 10 — Modo reposo atenuado tras 14 s durante la carga apagada, despertando al pulsar los botones de volumen.*

![Navegador ligero GNOME Web con AdBlock](docs/screenshots/11-web-ligero-adblock.png)
*Figura 11 — Navegador secundario ligero GNOME Web (`web-ligero`) con renderizado Cairo para Bay Trail y bloqueador de anuncios EasyList nativo.*


![Gestor Bluetooth nativo desde el icono blanco de la barra](docs/screenshots/12-bluetooth-manager.png)
*Figura 12 — Gestor Bluetooth (`blueman-manager`) desde el icono blanco de la barra (`ᛒ` / `•ᛒ•`), con enrutado automático de audio A2DP a altavoces externos.*

![App de Cámara Dual con frontal OV2680 y trasera 5 MP OV5648](docs/screenshots/13-camera-dual-app.png)
*Figura 13 — App `Cámara antiX Touch` (`edison-camera-app.py`) con previsualización en vivo y cambio instantáneo entre cámara frontal 2 MP `OV2680` y trasera 5 MP `OV5648`, foto JPEG, vídeo MP4 y miniatura de galería.*

---

## Guía previa: cómo instalar antiX o Debian en la bq Edison 3 Mini

> **Atajo directo:** Si prefieres arrancar una ISO Live ya preparada con todo integrado (tema táctil `EdisonTouch`, Goodix táctil, Bluetooth, cámara frontal OV2680, App de Cámara y wallpapers orientativos), utiliza directamente la variante **[antiX Touch](https://github.com/christiancabrero/antix-touch)**.

Si deseas instalar primero un **antiX Linux** oficial (recomendado) o **Debian** limpio:

1. **Prepara un USB de arranque UEFI 64 bits:**
   - Descarga la ISO de **antiX 26.x x64-full** (IceWM + kernel Linux 6.6+) o **Debian 13 (Trixie) amd64**.
   - Grábala en un pendrive con BalenaEtcher, Rufus (modo DD) o `dd if=imagen.iso of=/dev/sdX bs=4M status=progress`.
2. **Conecta un hub Micro-USB OTG:**
   - Conecta teclado USB, ratón USB y el pendrive de arranque (el panel táctil quedará operativo al terminar la post-instalación).
3. **Accede a la BIOS / Menú de arranque UEFI:**
   - Enciende la tablet pulsando repetidamente **`Esc`** o **`F7`** en el teclado USB.
   - Comprueba en la BIOS que **Secure Boot = Disabled** (la tablet usa UEFI 64 bits nativo, no requiere `bootia32.efi`).
   - Selecciona el pendrive USB en *Boot Override*.
   - *(Consejo)* En GRUB pulsa `e` y añade `intel_idle.max_cstate=1 processor.max_cstate=1` en la línea `linux` para evitar cuelgues Bay Trail durante la instalación.
4. **Instala en la eMMC interna de 16 GB:**
   - Instala sobre la eMMC interna (`/dev/mmcblk0` o `/dev/mmcblk1`).
   - Particionado recomendado para 16 GB: `256 MB EFI (FAT32)` + resto para `/` (`ext4`), usando **`zram`** en vez de partición swap para cuidar la memoria eMMC.
   - Si usas Debian netinst, instala `icewm`, `zzzfm`, `xorg`, `connman` y `firmware-realtek` (repositorio `non-free-firmware`) para el Wi-Fi RTL8723BS.
5. **Arranca el sistema instalado, conecta el Wi-Fi y ejecuta el script de post-instalación:**

---

## Instalación rápida

```bash
git clone https://github.com/christiancabrero/bq-edison-3-mini-linux.git
cd bq-edison-3-mini-linux
sudo ./install.sh --lang=es
```

### Actualizaciones del sistema y de los scripts

- **Actualizaciones oficiales del SO y kernel:** se reciben directamente desde los repositorios oficiales de antiX / Debian (`sudo apt update && sudo apt upgrade`).
- **Actualizaciones de los scripts táctiles:** puedes actualizar en cualquier momento los scripts, traducciones y tema directamente desde este repositorio de GitHub (o desde el acceso directo **Actualizar Scripts** / Ajustes Táctiles):

```bash
sudo edison-update-suite.sh
```

Para instalación desatendida con extras (GNOME Web AdBlock, Remmina 2.ª pantalla Win/Mac, exFAT/NTFS):
```bash
sudo ./install.sh --lang=es --scroll=natural --with-extras --yes
```

> **Importante:** Al terminar, realiza un **apagado completo (~5 segundos)** y vuelve a encender la tablet para cargar `/boot/acpi_goodix.cpio` y reiniciar el chip Goodix GT9271.

---

## Gestos táctiles y scroll suave

| Gesto | Acción |
| :--- | :--- |
| **Toque corto** | Clic izquierdo / abrir submenús de IceWM con 1 toque |
| **Doble toque** | Doble clic / abrir archivo, carpeta o app |
| **Arrastrar en espacio vacío** | Selección múltiple tipo Windows |
| **Arrastrar icono(s)** | Mover iconos o archivos seleccionados |
| **Pulsación larga (≥ 480 ms)** | Clic derecho puro (mantiene selección y menú abierto) |
| **Deslizar con 2 dedos (V / H)** | Scroll suave de alta resolución (`REL_WHEEL_HI_RES`) en modo Natural o Normal |
| **Toque rápido con 2 dedos** | Clic derecho instantáneo |

Cambiar dirección de scroll o idioma al instante:
```bash
edison-touch-settings.sh natural   # Estilo móvil (por defecto)
edison-touch-settings.sh normal    # Barra de desplazamiento clásica
edison-touch-settings.sh lang es   # Cambiar idioma (en / es / fr / zh / ja)
```

---

## Licencia

[Licencia MIT](LICENSE)
