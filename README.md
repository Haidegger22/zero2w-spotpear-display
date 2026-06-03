# Zero 2W + SpotPear 3.5" LCD G — настройка дисплея

Пошаговая инструкция по настройке дисплея **SpotPear 3.5" RPi LCD (G)** (ST7796S + XPT2046) на **Raspberry Pi Zero 2W** с Raspberry Pi OS Lite 64-bit (Trixie).

## Результат
- ✅ Дисплей 480×320, полный экран
- ✅ Читаемая консоль (зелёный текст на чёрном фоне)
- ✅ Быстрый отклик (~2 FPS, numpy)
- ✅ Авто-запуск при загрузке
- ✅ Белый курсор

---

## Шаг 1: Подключение дисплея

Дисплей подключается к 40-pin GPIO Zero 2W через **GH1.25 11-pin шлейф + переходную плату**.

### GPIO пины (подтверждено схемой производителя)

| Сигнал | BCM GPIO | Физический пин |
|--------|----------|----------------|
| LCD_BL | 18 | 12 |
| LCD_RST | 27 | 13 |
| LCD_DC | 22 | 15 |
| LCD_CS | 8 (SPI0 CE0) | 24 |
| SPI_MOSI | 10 | 19 |
| SPI_SCLK | 11 | 23 |
| SPI_MISO | 9 | 21 |
| VCC | 5V | 4 |
| GND | GND | 6 |

---

## Шаг 2: /boot/firmware/config.txt

Добавить в секцию `[all]`:

```ini
# SPI
dtparam=spi=on

# HDMI (для bcm2708_fb)
hdmi_force_hotplug=1
hdmi_group=2
hdmi_mode=87
hdmi_cvt 480 320 60 6 0 0 0
hdmi_drive=2

# FBTFT драйвер дисплея
dtoverlay=fbtft,spi0-0,ili9486,dc_pin=22,reset_pin=27,led_pin=18,speed=48000000,rotate=270,bgr,fps=30
```

**Важно:** `vc4-kms-v3d` должен быть **закомментирован**, иначе `/dev/fb0` не создастся.

---

## Шаг 3: /boot/firmware/cmdline.txt

Добавить `fbcon=map:0` для вывода консоли на `/dev/fb0`:

```
console=serial0,115200 console=tty1 root=PARTUUID=... rootfstype=ext4 fsck.repair=yes rootwait fbcon=map:0 ...
```

---

## Шаг 4: Установка пакетов

```bash
sudo apt-get update
sudo apt-get install -y python3-numpy python3-spidev
```

---

## Шаг 5: mirror_display.py

Создать `/home/pi/mirror_display.py`:

```python
#!/usr/bin/env python3
"""fb0 -> fb1: numpy-accelerated invert + bright pixels -> white"""
import numpy as np
import mmap, os, time
W, H = 480, 320

fd_src = os.open("/dev/fb0", os.O_RDONLY)
fd_dst = os.open("/dev/fb1", os.O_RDWR)
fs = mmap.mmap(fd_src, W*H*4, mmap.MAP_SHARED, mmap.PROT_READ)
fd = mmap.mmap(fd_dst, W*H*2, mmap.MAP_SHARED, mmap.PROT_READ|mmap.PROT_WRITE)

try:
    while True:
        src = np.frombuffer(fs, dtype=np.uint8).reshape(H, W, 4)
        b, g, r = src[:,:,0], src[:,:,1], src[:,:,2]
        
        # Invert colors
        r, g, b = 255-r, 255-g, 255-b
        
        # Bright pixels (cursor) -> white
        bright = (r > 180) | (g > 180) | (b > 180)
        r[bright] = 255
        g[bright] = 255
        b[bright] = 255
        
        # RGB565
        r5 = (r & 0xF8).astype(np.uint16)
        g6 = (g & 0xFC).astype(np.uint16)
        b5 = (b >> 3).astype(np.uint16)
        rgb565 = (r5 << 8) | (g6 << 3) | b5
        
        fd[:] = rgb565.tobytes()
except KeyboardInterrupt:
    pass
finally:
    fs.close(); fd.close()
    os.close(fd_src); os.close(fd_dst)
```

---

## Шаг 6: systemd сервис

Создать `/etc/systemd/system/mirror-display.service`:

```ini
[Unit]
Description=Mirror fb0 to fb1 for ST7796S display
After=multi-user.target
Wants=multi-user.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /home/pi/mirror_display.py
Restart=always
RestartSec=3
Nice=-5

[Install]
WantedBy=multi-user.target
```

Активировать:

```bash
sudo systemctl daemon-reload
sudo systemctl enable mirror-display.service
sudo systemctl start mirror-display.service
```

---

## Шаг 7: Перезагрузка и проверка

```bash
sudo reboot
```

После загрузки проверить:

```bash
fbset -i -fb /dev/fb0  # должно быть 480x320
fbset -i -fb /dev/fb1  # должно быть 480x320
systemctl status mirror-display.service  # active
```

---

## Как это работает

```
┌──────────────┐     ┌──────────────────┐     ┌─────────────────┐
│ bcm2708_fb   │────▶│ fb0 (480×320)    │────▶│ mirror_display  │
│ (HDMI faked) │     │ BGRA, fbcon      │     │ (numpy invert)  │
└──────────────┘     └──────────────────┘     └────────┬────────┘
                                                       │
                                              ┌────────▼────────┐
                                              │ fb1 (480×320)    │
                                              │ fb_ili9486 fbtft │
                                              │ rotate=270, bgr  │
                                              └────────┬────────┘
                                                       │
                                              ┌────────▼────────┐
                                              │ ST7796S дисплей │
                                              │ 480×320 пикселей│
                                              └─────────────────┘
```

---

## Проблемы и решения

| Проблема | Причина | Решение |
|----------|---------|---------|
| Чёрный экран | Неправильные пины DC/RST | DC=22, RST=27, BL=18 согласно схеме |
| Разноцветный шум | CS не в ALT0 | `pinctrl set 8 a0` |
| Зеркальный текст | rotate=270 + MX=1 | Убран mirror в скрипте |
| Медленный отклик | Python цикл по пикселям | Переписано на numpy |
| Цвета неестественные | RGB/BGR mismatch | Добавлен `bgr` в dtoverlay |

---

## Ссылки

- [SpotPear 3.5" RPi LCD (G) — документация](https://spotpear.com/wiki/Raspberry-Pi-LCD--3.5-inch-LCD-G-Display-Resistive-TouchScreen-ST7796-Pico-ESP32-Arduino-Pico-2-RP2040-RP2350.html)
- [SpotPear 3.5" RPi LCD (G) — магазин](https://spotpear.com/shop/Raspberry-Pi-LCD--3.5-inch-LCD-G-Display-Resistive-TouchScreen-ST7796-Pico-ESP32-Arduino-Pico-2-RP2040-RP2350.html)
- [Waveshare 3.5" RPi LCD (G)](https://www.waveshare.com/3.5inch-rpi-lcd-g.htm) — аналог
- [Waveshare ST7796 драйвер](https://files.waveshare.com/wiki/common/Waveshare-st7796s.zip)
- [Waveshare device tree overlay](https://files.waveshare.com/wiki/common/Waveshare35g.dtbo)
- [Waveshare Python demo](https://files.waveshare.com/wiki/3.5inch%20RPi%20LCD%20(G)/3inch5_RPi_LCD_G_RPI.zip)
- [Raspberry Pi GPIO pinout](https://pinout.xyz)

---

## Системная информация

- **Модель:** Raspberry Pi Zero 2W (512MB)
- **ОС:** Raspberry Pi OS Lite 64-bit (Trixie)
- **Ядро:** 6.18.33+rpt-rpi-v8
- **Дата настройки:** 2026-06-03/04
- **Настроено:** Джарвис 🤖 + Артём
