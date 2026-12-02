/*
 * Smart SOS — kolektor data GY-87 lewat Wi-Fi lokal.
 * Buka folder ini di Arduino IDE (nama folder = nama file).
 *
 * Board: ESP32S3 Dev Module
 *   USB CDC On Boot : Enabled
 *   Flash Size      : sesuai modul (sering 4MB atau 8MB)
 *   Upload Speed    : 921600
 * Paket board Espressif ESP32 versi 2.0.17 atau 3.x.
 *
 * Pin:
 *   SDA GY-87 = GPIO 8
 *   SCL GY-87 = GPIO 9
 *   Getar     = GPIO 4 (HIGH = hidup)
 *
 * Setiap client baru: kalibrasi diam, kalibrasi kompas, baru CSV 50 Hz.
 * Laptop join hotspot SOS-Collector / soscollect, lalu dari folder sketch ini:
 *   python collect_wifi.py
 *   python plot_realtime.py
 */

extern void collectorSetup();
extern void collectorLoop();

void setup() {
  collectorSetup();
}

void loop() {
  collectorLoop();
}
