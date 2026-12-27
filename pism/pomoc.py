# -*- coding: utf-8 -*-
"""PISM: oddělená správa stroje."""

import json
import logging
import os
import pwd
import socket
import struct
import threading
import time
from pathlib import Path

import stroj

WEB_UZIVATEL = "pism-web"
SLOZKA = Path("/run/pism")
SOCKET = SLOZKA / "pomoc.sock"
MEZ = 8_000_000
_zamek = threading.Lock()

POVOLENE = {
    "stroj": {
        "prehled", "rychlost_site", "sit", "disky", "slozky", "system", "sluzby",
        "wifi_site", "smart", "nastav_jmeno", "nastav_adresu", "nastav_obecne",
        "wifi_pripoj", "zaloz_slozku", "nastav_pravo", "nastav_prava", "smaz_slozku",
        "nastav_sluzbu", "je_podporovany_vetrak", "vetrak_stav", "nastav_vetrak", "restartovat", "vypnout", "vytvor_svazek", "smaz_disk",
        "odeber_disk", "formatuj_disk", "zajisti_ucet", "nastav_aktivni", "smaz_ucet",
        "over_heslo", "disky_k_pridani", "pripoj_datovy_oddil",
        "znacka_stroje", "zajisti_ssh_zakaz", "obnov_ftp_po_certifikatu",
    },
    "raid": {
        "varovani", "konfigurace", "pripoj", "odeber", "formatuj", "zaloz",
        "uklid_odebrane",
    },
    "cas": {
        "stav", "nastav_zdroj", "nastav_server", "nastav_rucne", "nastav_pasmo",
    },
    "aktualizace": {
        "proved", "texty", "polozky", "je_novejsi",
    },
    "server": {
        "zajisti_certifikat",
    },
    "zaloha": {"exportuj", "obnov", "ceka_na_restart"},
}


def jsem_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


def potrebuje_pomoc():
    if os.name != "posix" or not hasattr(os, "geteuid"):
        return False
    if os.geteuid() == 0:
        return False
    return Path("/opt/pism").is_dir()


def _uid_webu():
    try:
        return pwd.getpwnam(WEB_UZIVATEL).pw_uid
    except KeyError:
        return -1


def _posli(spojeni, data):
    telo = json.dumps(data, ensure_ascii=False).encode("utf-8")
    if len(telo) > MEZ:
        raise stroj.StrojChyba("Správa stroje teď nejde.")
    spojeni.sendall(len(telo).to_bytes(4, "big") + telo)


def _prijmi(spojeni):
    hlavicka = b""
    while len(hlavicka) < 4:
        kus = spojeni.recv(4 - len(hlavicka))
        if not kus:
            raise stroj.StrojChyba("Správa stroje teď nejde.")
        hlavicka += kus
    delka = int.from_bytes(hlavicka, "big")
    if delka < 2 or delka > MEZ:
        raise stroj.StrojChyba("Správa stroje teď nejde.")
    telo = b""
    while len(telo) < delka:
        kus = spojeni.recv(delka - len(telo))
        if not kus:
            raise stroj.StrojChyba("Správa stroje teď nejde.")
        telo += kus
    return json.loads(telo.decode("utf-8"))


def volej(modul, funkce, args=None, kwargs=None):
    args = list(args or [])
    kwargs = dict(kwargs or {})
    if jsem_root() or not potrebuje_pomoc():
        return _proved(modul, funkce, args, kwargs)
    try:
        spojeni = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        spojeni.settimeout(300)
        spojeni.connect(str(SOCKET))
        try:
            _posli(spojeni, {"m": modul, "f": funkce, "a": args, "k": kwargs})
            odpoved = _prijmi(spojeni)
        finally:
            spojeni.close()
    except stroj.StrojChyba:
        raise
    except Exception as chyba:
        raise stroj.StrojChyba("Správa stroje teď nejde.") from chyba
    if not isinstance(odpoved, dict):
        raise stroj.StrojChyba("Správa stroje vrátila neplatnou odpověď.")
    if not odpoved.get("ok"):
        raise stroj.StrojChyba(str(odpoved.get("h") or "Správa stroje teď nejde."))
    return odpoved.get("v")


def _modul(jmeno):
    if jmeno == "stroj":
        return stroj
    if jmeno == "raid":
        import raid
        return raid
    if jmeno == "cas":
        import cas
        return cas
    if jmeno == "aktualizace":
        import aktualizace
        return aktualizace
    if jmeno == "server":
        import server
        return server
    if jmeno == "zaloha":
        import zaloha
        return zaloha
    raise stroj.StrojChyba("Správa stroje teď nejde.")


def _proved(modul, funkce, args, kwargs):
    if funkce not in POVOLENE.get(modul, ()):
        raise stroj.StrojChyba("Správa stroje teď nejde.")
    cil = getattr(_modul(modul), funkce, None)
    if not callable(cil):
        raise stroj.StrojChyba("Správa stroje teď nejde.")
    vysledek = cil(*args, **kwargs)
    if modul == "server" and funkce == "zajisti_certifikat":
        _priprav_data()
    return vysledek


class Obal:
    def __init__(self, jmeno, modul):
        self._jmeno = jmeno
        self._modul = modul

    def __getattr__(self, name):
        hodnota = getattr(self._modul, name)
        if name.startswith("_") or isinstance(hodnota, type) or not callable(hodnota):
            return hodnota

        def proxy(*args, **kwargs):
            return volej(self._jmeno, name, args, kwargs)

        return proxy


def obal(jmeno, modul):
    return Obal(jmeno, modul)


def _peer_ok(spojeni):
    try:
        creds = spojeni.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
        _pid, uid, _gid = struct.unpack("3i", creds)
    except OSError:
        return False
    return uid in {0, _uid_webu()}


def _obsluz(spojeni):
    try:
        if not _peer_ok(spojeni):
            _posli(spojeni, {"ok": False, "h": "Správa stroje teď nejde."})
            return
        zadost = _prijmi(spojeni)
        if not isinstance(zadost, dict):
            raise stroj.StrojChyba("Správa stroje teď nejde.")
        with _zamek:
            vysledek = _proved(
                str(zadost.get("m") or ""),
                str(zadost.get("f") or ""),
                list(zadost.get("a") or []),
                dict(zadost.get("k") or {}),
            )
        _posli(spojeni, {"ok": True, "v": vysledek})
    except stroj.StrojChyba as chyba:
        try:
            _posli(spojeni, {"ok": False, "h": str(chyba)})
        except Exception:
            pass
    except Exception:
        logging.exception("Neočekávaná chyba ve správě stroje PISM.")
        try:
            _posli(spojeni, {"ok": False, "h": "Správa stroje teď nejde."})
        except Exception:
            pass
    finally:
        try:
            spojeni.close()
        except OSError:
            pass


def _priprav_data():
    data = stroj.DATA
    data.mkdir(parents=True, exist_ok=True)
    try:
        uid = pwd.getpwnam(WEB_UZIVATEL).pw_uid
        gid = pwd.getpwnam(WEB_UZIVATEL).pw_gid
    except KeyError:
        return
    for koren, slozky, soubory in os.walk(data):
        try:
            os.chown(koren, uid, gid)
        except OSError:
            pass
        for jmeno in slozky + soubory:
            try:
                os.chown(Path(koren) / jmeno, uid, gid)
            except OSError:
                pass
    try:
        data.chmod(0o700)
    except OSError:
        pass
    ucty = data / "uzivatele.json"
    if ucty.is_file():
        try:
            ucty.chmod(0o600)
        except OSError:
            pass


def _hlidej_obnovu():
    import zaloha
    while True:
        try:
            if zaloha.STAV_OBNOVY.is_file():
                with _zamek:
                    zaloha.aktivuj_certifikat()
                    zaloha.dokoncit_obnovu()
        except (OSError, ValueError, stroj.StrojChyba):
            pass
        time.sleep(20)


def main():
    if not jsem_root():
        raise SystemExit(1)
    SLOZKA.mkdir(parents=True, exist_ok=True)
    try:
        SOCKET.unlink()
    except OSError:
        pass
    _priprav_data()
    try:
        stroj.zajisti_ssh_zakaz()
    except Exception:
        pass
    try:
        import raid
        raid.uklid_odebrane()
    except Exception:
        pass
    try:
        import zaloha
        zaloha.aktivuj_certifikat()
        import server
        server.zajisti_certifikat()
    except Exception:
        pass
    try:
        stroj.obnov_ftp_po_certifikatu()
    except Exception:
        pass
    _priprav_data()
    sluzba = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sluzba.bind(str(SOCKET))
    os.chmod(SOCKET, 0o660)
    try:
        uid = pwd.getpwnam(WEB_UZIVATEL).pw_uid
        gid = pwd.getpwnam(WEB_UZIVATEL).pw_gid
        os.chown(SOCKET, 0, gid)
    except (KeyError, OSError):
        pass
    sluzba.listen(16)
    threading.Thread(target=_hlidej_obnovu, daemon=True).start()
    while True:
        spojeni, _ = sluzba.accept()
        threading.Thread(target=_obsluz, args=(spojeni,), daemon=True).start()


if __name__ == "__main__":
    main()
