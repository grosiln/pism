#!/usr/bin/env python3
"""Větrák na Raspberry Pi 4. Pin, ruční otáčky, nebo křivka podle teploty."""

import json
import time
from pathlib import Path

import RPi.GPIO as GPIO

from stroj import VYKONY_KRIVKY_VETRAKU

PINY = {
    3: 2, 5: 3, 7: 4, 8: 14, 10: 15, 11: 17, 12: 18, 13: 27, 15: 22,
    16: 23, 18: 24, 19: 10, 21: 9, 22: 25, 23: 11, 24: 8, 26: 7,
    29: 5, 31: 6, 32: 12, 33: 13, 35: 19, 36: 16, 37: 26, 38: 20, 40: 21,
}
SOUBOR = Path("/var/lib/pism/vetrak.json")
STAV = "/run/pism-vetrak"
VYCHOZI = {
    "pin": 8,
    "rezim": "krivka",
    "procent": 70,
    "krivka": (
        {"teplota": 40, "procent": 30},
        {"teplota": 50, "procent": 50},
        {"teplota": 60, "procent": 75},
        {"teplota": 70, "procent": 100},
    ),
}


def teplota():
    with open("/sys/class/thermal/thermal_zone0/temp", encoding="ascii") as handle:
        return int(handle.read().strip()) / 1000


def nacti():
    nastaveni = {
        "pin": VYCHOZI["pin"],
        "rezim": VYCHOZI["rezim"],
        "procent": VYCHOZI["procent"],
        "krivka": [dict(krok) for krok in VYCHOZI["krivka"]],
    }
    if not SOUBOR.is_file():
        return nastaveni
    try:
        data = json.loads(SOUBOR.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return nastaveni
    if not isinstance(data, dict):
        return nastaveni
    pin = data.get("pin")
    rezim = str(data.get("rezim") or "")
    procent = data.get("procent")
    krivka = data.get("krivka")
    if pin in PINY:
        nastaveni["pin"] = pin
    if rezim in ("rucne", "krivka"):
        nastaveni["rezim"] = rezim
    if isinstance(procent, int) and procent in range(0, 101, 10):
        nastaveni["procent"] = procent
    if isinstance(krivka, list) and krivka:
        kroky = []
        for krok in krivka:
            if not isinstance(krok, dict):
                continue
            try:
                stupne = int(krok.get("teplota"))
                vykon = int(krok.get("procent"))
            except (TypeError, ValueError):
                continue
            if 20 <= stupne <= 90 and vykon in VYKONY_KRIVKY_VETRAKU:
                kroky.append({"teplota": stupne, "procent": vykon})
        if kroky:
            nastaveni["krivka"] = sorted(kroky, key=lambda krok: krok["teplota"])
    return nastaveni


def dalsi(stupne, aktualni, krivka):
    cil = 0
    for krok in krivka:
        zap = krok["teplota"]
        vyp = zap - 5
        prah = vyp if aktualni >= krok["procent"] and krok["procent"] > 0 else zap
        if stupne >= prah:
            cil = krok["procent"]
    return cil


def zapis(stupne, procent):
    with open(STAV, "w", encoding="ascii") as handle:
        handle.write(f"{stupne:.1f} {procent}\n")


def main():
    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)
    nastaveni = nacti()
    pin = PINY[nastaveni["pin"]]
    GPIO.setup(pin, GPIO.OUT)
    pwm = GPIO.PWM(pin, 100)
    aktualni = 0
    pwm.start(0)
    zapis(teplota(), 0)
    try:
        while True:
            nove = nacti()
            if nove["pin"] != nastaveni["pin"]:
                pwm.stop()
                GPIO.cleanup()
                nastaveni = nove
                pin = PINY[nastaveni["pin"]]
                GPIO.setmode(GPIO.BCM)
                GPIO.setup(pin, GPIO.OUT)
                pwm = GPIO.PWM(pin, 100)
                aktualni = 0
                pwm.start(0)
            else:
                nastaveni = nove
            stupne = teplota()
            if nastaveni["rezim"] == "rucne":
                cil = nastaveni["procent"]
            else:
                cil = dalsi(stupne, aktualni, nastaveni["krivka"])
            if cil != aktualni:
                if aktualni == 0 and cil > 0:
                    pwm.ChangeDutyCycle(100)
                    time.sleep(0.5)
                pwm.ChangeDutyCycle(cil)
                aktualni = cil
            zapis(stupne, aktualni)
            time.sleep(2)
    finally:
        pwm.stop()
        GPIO.cleanup()


if __name__ == "__main__":
    main()
