# -*- coding: utf-8 -*-
"""PISM: přihlášení a plocha."""

import hashlib
import hmac
import json
import logging
import os
import secrets
import ssl
import subprocess
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import stroj
import napoveda
import raid
import cas
import dar
import aktualizace
import pomoc
import zaloha

if pomoc.potrebuje_pomoc():
    stroj = pomoc.obal("stroj", stroj)
    raid = pomoc.obal("raid", raid)
    cas = pomoc.obal("cas", cas)
    aktualizace = pomoc.obal("aktualizace", aktualizace)
    zaloha = pomoc.obal("zaloha", zaloha)

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
DATA = stroj.DATA
USERS = DATA / "uzivatele.json"
PORT = 443
PORT_HTTP = 80
_ssl_zamek = threading.Lock()
_ssl_kontext = None
_https_server = None
SPRAVCE = "admin"
SMAZANI = ("SMAZAT", "DELETE")
ODEBRANI = ("ODEBRAT", "REMOVE")
MIN_HESLO = 8
PRAVIDLA_PRVNIHO_HESLA = {
    "delka": MIN_HESLO,
    "velka": 1,
    "cislice": 4,
    "specialni_znaky": "!@#$%&*?+-_=.,",
}
VYCHOZI_HESLO = "pismnas"
ZAMEK_POKUSU = 8
ZAMEK_DELKA = 15 * 60
CERT = DATA / "pism.crt"
KLIC_CERT = DATA / "pism.key"
STAV_CERT = DATA / "pism.cert.json"
CERT_DNI = 3650
CERT_OBNOVA = 30 * 24 * 3600


def _je_spravce(jmeno, zaznam):
    typ = str((zaznam or {}).get("typ") or "")
    if typ == "spravce":
        return True
    if typ == "uzivatel":
        return False
    return jmeno == SPRAVCE


def _ucet_aktivni(zaznam):
    return isinstance(zaznam, dict) and bool(zaznam.get("aktivni", True))


def _pocet_spravcu(users):
    return sum(
        1 for jmeno, zaznam in users.items()
        if _je_spravce(jmeno, zaznam) and _ucet_aktivni(zaznam)
    )


def _zrus_relace_uctu(ucet, krome=""):
    for token, zaznam in list(_sessions.items()):
        jmeno = zaznam if isinstance(zaznam, str) else str((zaznam or {}).get("ucet") or "")
        if jmeno == ucet and token != krome:
            _sessions.pop(token, None)


def _musi_zmenit_heslo(zaznam):
    return isinstance(zaznam, dict) and bool(zaznam.get("zmenit_heslo"))


def _chyba_prvniho_hesla(heslo):
    pravidla = PRAVIDLA_PRVNIHO_HESLA
    if not isinstance(heslo, str) or len(heslo) < pravidla["delka"]:
        return "Heslo má mít aspoň 8 znaků."
    velka = cislice = specialni = 0
    for znak in heslo:
        kategorie = unicodedata.category(znak)
        if "0" <= znak <= "9":
            cislice += 1
        elif znak in pravidla["specialni_znaky"]:
            specialni += 1
        elif kategorie == "Lu":
            velka += 1
        elif not kategorie.startswith(("L", "M")):
            return "Použij jen písmena, číslice 0–9 a uvedené speciální znaky."
    if velka < pravidla["velka"] or cislice < pravidla["cislice"] or not specialni:
        return "Heslo nesplňuje podmínky pro první změnu."
    return ""


def _zajisti_vychoziho_spravce():
    with _lock:
        if USERS.exists():
            try:
                users = _nacti_uzivatele()
            except (OSError, json.JSONDecodeError):
                return
            if users:
                return
        sul = secrets.token_hex(16)
        _uloz_uzivatele({
            SPRAVCE: {
                "sul": sul, "heslo": _hash_heslo(VYCHOZI_HESLO, sul),
                "aktivni": True, "typ": "spravce", "zmenit_heslo": True,
            }
        })
    try:
        stroj.zajisti_ucet(SPRAVCE, VYCHOZI_HESLO)
    except stroj.StrojChyba:
        pass
    _zapis("vychozi spravce")


def _udaje_stroje():
    jmeno = ""
    adresa = ""
    rezim = ""
    try:
        data = stroj.sit() or {}
        jmeno = str(data.get("jmeno") or "").strip()
        lan = data.get("lan") or {}
        wifi = data.get("wifi") or {}
        vychozi = str((data.get("obecne") or {}).get("vychozi") or "")
        if vychozi == "wifi" and wifi.get("adresa"):
            zdroj = wifi
        elif lan.get("adresa"):
            zdroj = lan
        else:
            zdroj = wifi if wifi.get("adresa") else lan
        adresa = str(zdroj.get("adresa") or "").strip()
        rezim = str(zdroj.get("rezim") or "").strip()
    except Exception:
        pass
    if not jmeno:
        try:
            jmeno = Path("/etc/hostname").read_text(encoding="utf-8").strip()
        except OSError:
            jmeno = ""
    return {"jmeno": jmeno, "adresa": adresa, "rezim": rezim}


PLOCHA = [
    {"id": "sit", "nazev": "Síť"},
    {"id": "disky", "nazev": "Disky"},
    {"id": "uzivatele", "nazev": "Uživatelé"},
    {"id": "slozky", "nazev": "Sdílené složky"},
    {"id": "sluzby", "nazev": "Služby"},
    {"id": "cas", "nazev": "Datum a čas"},
    {"id": "system", "nazev": "Informace o systému"},
    {"id": "napoveda", "nazev": "Nápověda"},
    {"id": "studio", "nazev": "GrosiStudio"},
    {"id": "dar", "nazev": "Darovat"},
]

_lock = threading.Lock()
_zapisovy_zamek = threading.Lock()
_obnova_ceka = False
_sessions = {}
_neuspechy = {}
RELACE = 12 * 3600


def _hash_heslo(heslo, sul):
    return hashlib.scrypt(
        heslo.encode("utf-8"), salt=sul.encode("utf-8"), n=2**14, r=8, p=1, dklen=32
    ).hex()


def _stare_heslo(heslo, sul):
    return hashlib.pbkdf2_hmac(
        "sha256", heslo.encode("utf-8"), sul.encode("utf-8"), 120000
    ).hex()


def _uloz_relaci(token, ucet):
    _sessions[token] = {"ucet": ucet, "do": time.time() + RELACE}


def _jmeno_relace(token):
    zaznam = _sessions.get(token)
    if isinstance(zaznam, str):
        return zaznam
    if not isinstance(zaznam, dict):
        return ""
    if float(zaznam.get("do") or 0) < time.time():
        _sessions.pop(token, None)
        return ""
    return str(zaznam.get("ucet") or "")


def _zamek_plati(klic):
    zaznam = _neuspechy.get(klic)
    if not zaznam:
        return False
    pocet, dokdy = zaznam
    if dokdy and dokdy <= time.time():
        _neuspechy.pop(klic, None)
        return False
    return pocet >= ZAMEK_POKUSU and dokdy > time.time()


def _prihlaseni_ceka(ip, ucet):
    if _zamek_plati("ip:" + ip):
        return True
    if ucet and _zamek_plati("ucet:" + ucet):
        return True
    return False


def _spocitej_neuspech(ip, ucet):
    klice = ["ip:" + ip]
    if ucet:
        klice.append("ucet:" + ucet)
    ted = time.time()
    for klic in klice:
        pocet, dokdy = _neuspechy.get(klic) or [0, 0]
        if dokdy and dokdy <= ted:
            pocet = 0
        if pocet >= ZAMEK_POKUSU and dokdy > ted:
            continue
        pocet += 1
        if pocet >= ZAMEK_POKUSU:
            _neuspechy[klic] = [pocet, ted + ZAMEK_DELKA]
        else:
            _neuspechy[klic] = [pocet, 0]


def _vynuluj_neuspech(ip, ucet):
    _neuspechy.pop("ip:" + ip, None)
    if ucet:
        _neuspechy.pop("ucet:" + ucet, None)


def _nacti_uzivatele():
    if not USERS.exists():
        return {}
    return json.loads(USERS.read_text(encoding="utf-8"))


def _uloz_uzivatele(data):
    DATA.mkdir(exist_ok=True)
    try:
        DATA.chmod(0o700)
    except OSError:
        pass
    docasny = USERS.with_name("uzivatele.json.tmp")
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with docasny.open("w", encoding="utf-8") as soubor:
        soubor.write(text)
        soubor.flush()
        os.fsync(soubor.fileno())
    docasny.chmod(0o600)
    os.replace(docasny, USERS)
    USERS.chmod(0o600)


def _zapis(text):
    try:
        DATA.mkdir(exist_ok=True)
        soubor = DATA / "zaznam.log"
        radek = time.strftime("%Y-%m-%d %H:%M:%S") + " " + str(text).replace("\n", " ").replace("\r", " ") + "\n"
        with soubor.open("a", encoding="utf-8") as zapis:
            zapis.write(radek)
        soubor.chmod(0o600)
    except OSError:
        pass


def _openssl():
    if subprocess.run(["openssl", "version"], capture_output=True).returncode == 0:
        return
    subprocess.run(
        ["apt-get", "install", "-y", "openssl"],
        capture_output=True,
        text=True,
        check=True,
    )


def _jmeno_stroje():
    soubor = Path("/etc/hostname")
    if soubor.is_file():
        jmeno = soubor.read_text(encoding="utf-8").strip().lower()
        if jmeno:
            return jmeno
    return "pism"


def _adresy_stroje():
    nalezene = ["127.0.0.1"]
    try:
        text = subprocess.run(
            ["hostname", "-I"], capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        text = ""
    for kus in text.split():
        if kus.count(".") == 3 and kus not in nalezene:
            nalezene.append(kus)
    return nalezene


def _otisk_certifikatu():
    return {"jmeno": _jmeno_stroje(), "adresy": _adresy_stroje()}


def _stav_certifikatu():
    if not STAV_CERT.is_file():
        return {}
    try:
        data = json.loads(STAV_CERT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _certifikat_konci():
    if not CERT.is_file():
        return True
    beh = subprocess.run(
        ["openssl", "x509", "-in", str(CERT), "-noout", "-checkend", str(CERT_OBNOVA)],
        capture_output=True,
        text=True,
    )
    return beh.returncode != 0


def _vyrob_certifikat(otisk):
    DATA.mkdir(parents=True, exist_ok=True)
    jmeno = otisk["jmeno"]
    casti = [f"DNS:{jmeno}", f"DNS:{jmeno}.local"]
    for adresa in otisk["adresy"]:
        casti.append(f"IP:{adresa}")
    subprocess.run([
        "openssl", "req", "-x509", "-newkey", "rsa:2048", "-sha256",
        "-days", str(CERT_DNI), "-nodes",
        "-keyout", str(KLIC_CERT),
        "-out", str(CERT),
        "-subj", f"/CN={jmeno}",
        "-addext", "subjectAltName=" + ",".join(casti),
    ], capture_output=True, text=True, check=True)
    KLIC_CERT.chmod(0o600)
    CERT.chmod(0o644)
    STAV_CERT.write_text(json.dumps(otisk, ensure_ascii=False, indent=2), encoding="utf-8")
    STAV_CERT.chmod(0o644)


def _zajisti_certifikat():
    _openssl()
    otisk = _otisk_certifikatu()
    if (
        CERT.is_file()
        and KLIC_CERT.is_file()
        and _stav_certifikatu() == otisk
        and not _certifikat_konci()
    ):
        return False
    _vyrob_certifikat(otisk)
    return True


def zajisti_certifikat():
    if pomoc.potrebuje_pomoc():
        return pomoc.volej("server", "zajisti_certifikat")
    return _zajisti_certifikat()


def _cookie(hodnota, vek):
    return f"pism={hodnota}; Path=/; Max-Age={vek}; HttpOnly; SameSite=Lax; Secure"


def _token_z_cookie(header):
    for part in (header or "").split(";"):
        part = part.strip()
        if part.startswith("pism="):
            return part[5:]
    return ""


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, fmt, *args):
        return

    def _json(self, code, obj, cookie=None):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._api_odpoved_zacala = True
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(raw)

    def _soubor(self, name):
        path = WEB / name
        if not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        typ = "text/html; charset=utf-8"
        if name.endswith(".css"):
            typ = "text/css; charset=utf-8"
        elif name.endswith(".js"):
            typ = "text/javascript; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self, mez=10000):
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if not 0 <= length <= mez:
                return None
            data = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            return data if isinstance(data, dict) else None
        except (ValueError, RecursionError):
            return None

    def _ucet(self):
        token = _token_z_cookie(self.headers.get("Cookie"))
        with _lock:
            jmeno = _jmeno_relace(token)
            if not jmeno:
                return ""
            try:
                zaznam = _nacti_uzivatele().get(jmeno)
            except (OSError, json.JSONDecodeError):
                return ""
            if not _ucet_aktivni(zaznam):
                if token:
                    _sessions.pop(token, None)
                return ""
            return jmeno

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._soubor("index.html")
            return
        if path == "/style.css":
            self._soubor("style.css")
            return
        if path == "/app.js":
            self._soubor("app.js")
            return
        if path == "/preklad.js":
            self._soubor("preklad.js")
            return
        if path == "/grosistudio-logo.png":
            logo = (ROOT / "grosistudio-logo.png").resolve()
            if logo.parent != ROOT or not logo.is_file():
                self.send_error(404)
                return
            data = logo.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path == "/pism.crt":
            try:
                zajisti_certifikat()
                data = CERT.read_bytes()
            except Exception:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/x-x509-ca-cert")
            self.send_header("Content-Disposition", 'attachment; filename="pism.crt"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if path.startswith("/api/"):
            self._proved_api(self._proved_get, path)
        else:
            self.send_error(404)

    def _proved_api(self, akce, path):
        self._api_odpoved_zacala = False
        try:
            akce(path)
        except Exception as chyba:
            if isinstance(chyba, stroj.StrojChyba):
                kod, hlaseni = 400, str(chyba)
            else:
                logging.exception("Chyba požadavku PISM: %s %r", self.command, path)
                kod, hlaseni = 500, "PISM narazilo na chybu při zpracování požadavku."
            if self._api_odpoved_zacala:
                self.close_connection = True
                return
            try:
                self._json(kod, {"ok": False, "hlaseni": hlaseni})
            except OSError:
                self.close_connection = True

    def _proved_get(self, path):
        if path == "/api/stav":
            _zajisti_vychoziho_spravce()
            ucet = self._ucet()
            spravce = False
            zmenit = False
            if ucet:
                self._normalizuj_ucty()
                with _lock:
                    zaznam = _nacti_uzivatele().get(ucet)
                    spravce = _je_spravce(ucet, zaznam)
                    zmenit = _musi_zmenit_heslo(zaznam)
            self._json(200, {
                "ok": True, "prvni": False, "prihlasen": bool(ucet),
                "ucet": ucet or "", "spravce": spravce, "zmenit_heslo": zmenit,
                **({"pravidla_hesla": PRAVIDLA_PRVNIHO_HESLA} if zmenit else {}),
                "verze": stroj.VERZE,
                "vystaveno": stroj.VYSTAVENO, "znacka": stroj.znacka_stroje(),
                **_udaje_stroje(),
            })
            return
        if path == "/api/prehled":
            if not self._chtej():
                return
            self._proved(stroj.prehled)
            return
        if path == "/api/prehled/rychlost":
            if not self._chtej():
                return
            self._proved(stroj.rychlost_site)
            return
        if not self._chtej_spravu():
            return
        if path == "/api/plocha":
            polozky = list(PLOCHA)
            try:
                if stroj.je_podporovany_vetrak():
                    polozky.insert(7, {"id": "vetrak", "nazev": "Větrák"})
            except Exception:
                pass
            self._json(200, {"ok": True, "polozky": aktualizace.polozky(polozky)})
            return
        cteni = {
            "/api/sit": stroj.sit,
            "/api/disky": stroj.disky,
            "/api/disky/k-pridani": stroj.disky_k_pridani,
            "/api/disky/raid": raid.varovani,
            "/api/disky/raid/konfigurace": raid.konfigurace,
            "/api/napoveda": napoveda.texty,
            "/api/slozky": stroj.slozky,
            "/api/system": stroj.system,
            "/api/sluzby": stroj.sluzby,
            "/api/cas": cas.stav,
            "/api/vetrak": stroj.vetrak_stav,
            "/api/dar": dar.texty,
            "/api/aktualizace": aktualizace.texty,
            "/api/uzivatele": self._seznam_uctu,
            "/api/wifi": stroj.wifi_site,
        }
        if path == "/api/disky/smart":
            from urllib.parse import parse_qs, urlsplit
            dotaz = parse_qs(urlsplit(self.path).query)
            klic = (dotaz.get("disk") or [""])[0]
            self._proved(lambda: stroj.smart(klic))
            return
        if path in cteni:
            self._proved(cteni[path])
            return
        self._json(404, {"ok": False, "hlaseni": "Tato funkce PISM není dostupná."})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path.startswith("/api/"):
            self._proved_api(self._prijmi_post, path)
        else:
            self.send_error(404)

    def _prijmi_post(self, path):
        data = self._body(4_010_000 if path == "/api/zaloha/obnovit" else 10000)
        if data is None:
            self._json(400, {"ok": False, "hlaseni": "Požadavek se nepovedl."})
            return
        with _zapisovy_zamek:
            self._proved_post(path, data)

    def _proved_post(self, path, data):
        if path == "/api/prihlaseni":
            self._prihlaseni(data)
            return
        if path == "/api/odhlaseni":
            token = _token_z_cookie(self.headers.get("Cookie"))
            with _lock:
                _sessions.pop(token, None)
            self._json(200, {"ok": True}, _cookie("", 0))
            return
        if path == "/api/heslo":
            self._zmena_hesla(data)
            return
        if path == "/api/zaloha/obnovit":
            if self._chtej_obnovu():
                self._obnov_konfiguraci(data)
            return
        if not self._chtej_spravu():
            return
        if _obnova_ceka and path not in {"/api/system/restart", "/api/system/vypnout"}:
            self._json(409, {"ok": False, "hlaseni": "Po obnově konfigurace zařízení nejdřív restartuj."})
            return
        akce = {
            "/api/zaloha/stahnout": lambda: zaloha.exportuj(data.get("heslo"), data.get("jazyk", "cs")),
            "/api/sit/jmeno": lambda: _po_siti(lambda: stroj.nastav_jmeno(data.get("jmeno"))),
            "/api/sit/adresa": lambda: _po_siti(lambda: stroj.nastav_adresu(
                data.get("rozhrani"), data.get("rezim"), data.get("adresa"),
                data.get("maska"), data.get("brana"),
            )),
            "/api/sit/obecne": lambda: stroj.nastav_obecne(
                data.get("vychozi"), data.get("dns"), data.get("dns2"),
            ),
            "/api/sit/wifi": lambda: _po_siti(lambda: stroj.wifi_pripoj(data.get("ssid"), data.get("heslo"))),
            "/api/disky/svazek": lambda: self._svazek(data),
            "/api/disky/pripojit": lambda: stroj.pripoj_datovy_oddil(
                str(data.get("disk") or ""), data.get("totoznost"),
                str(data.get("oddil") or ""), str(data.get("uuid") or "")),
            "/api/disky/smazat": lambda: self._smaz_disk(data),
            "/api/disky/odebrat": lambda: self._odeber_disk(data),
            "/api/disky/format": lambda: self._format_disk(data),
            "/api/disky/raid/pripojit": lambda: raid.pripoj(),
            "/api/disky/raid/zalozit": lambda: self._raid(data),
            "/api/disky/raid/odebrat": lambda: self._odeber_raid(data),
            "/api/disky/raid/format": lambda: self._format_raid(data),
            "/api/uzivatele": lambda: self._novy_ucet(data),
            "/api/uzivatele/upravit": lambda: self._upravit_ucet(data),
            "/api/uzivatele/smazat": lambda: self._odeber_ucet(data),
            "/api/slozky": lambda: stroj.zaloz_slozku(data.get("nazev"), str(data.get("disk") or "")),
            "/api/slozky/pravo": lambda: stroj.nastav_pravo(data.get("nazev"), data.get("ucet"), data.get("pravo")),
            "/api/slozky/prava": lambda: stroj.nastav_prava(data.get("nazev"), data.get("prava")),
            "/api/slozky/smazat": lambda: stroj.smaz_slozku(data.get("nazev")),
            "/api/sluzby": lambda: stroj.nastav_sluzbu(data.get("id"), data.get("zapnuto")),
            "/api/cas/zdroj": lambda: cas.nastav_zdroj(bool(data.get("ntp"))),
            "/api/cas/server": lambda: cas.nastav_server(data.get("volba"), data.get("adresa")),
            "/api/cas/rucne": lambda: cas.nastav_rucne(data.get("datum"), data.get("hodina")),
            "/api/cas/pasmo": lambda: cas.nastav_pasmo(data.get("pasmo")),
            "/api/vetrak": lambda: stroj.nastav_vetrak(
                data.get("pin"), data.get("rezim"), data.get("procent"), data.get("krivka"),
            ),
            "/api/system/restart": stroj.restartovat,
            "/api/system/vypnout": stroj.vypnout,
            "/api/aktualizace": aktualizace.proved,
        }
        if path in akce:
            _zapis("spravce " + (self._ucet() or "-") + " " + path)
            self._proved(akce[path])
            return
        self._json(404, {"ok": False, "hlaseni": "Tato funkce PISM není dostupná."})

    def _chtej_obnovu(self):
        ucet = self._ucet()
        if not ucet:
            self._json(401, {"ok": False, "hlaseni": "Nejsi přihlášen."})
            return False
        with _lock:
            spravce = _je_spravce(ucet, _nacti_uzivatele().get(ucet))
        if not spravce:
            self._json(403, {"ok": False, "hlaseni": "Správu dělá jen správce."})
        return spravce

    def _obnov_konfiguraci(self, data):
        global _obnova_ceka
        if _obnova_ceka:
            self._json(409, {"ok": False, "hlaseni": "Po obnově konfigurace zařízení nejdřív restartuj."})
            return
        if data.get("potvrzeno") is not True:
            self._json(400, {"ok": False, "hlaseni": "Potvrď obnovu konfigurace."})
            return
        try:
            vysledek = zaloha.obnov(data.get("soubor"), data.get("heslo"))
        except stroj.StrojChyba as chyba:
            self._json(400, {"ok": False, "hlaseni": str(chyba)})
            return
        with _lock:
            _sessions.clear()
            _neuspechy.clear()
        _obnova_ceka = bool(vysledek.get("restart"))
        _zapis("obnovena konfigurace")
        self._json(200, {"ok": True, **vysledek}, _cookie("", 0))

    def _chtej(self):
        ucet = self._ucet()
        if not ucet:
            self._json(401, {"ok": False, "hlaseni": "Nejsi přihlášen."})
            return False
        with _lock:
            zaznam = _nacti_uzivatele().get(ucet)
        if _musi_zmenit_heslo(zaznam):
            self._json(403, {"ok": False, "hlaseni": "Nejdřív změň heslo správce."})
            return False
        return True

    def _chtej_spravu(self):
        if not self._chtej():
            return False
        self._normalizuj_ucty()
        ucet = self._ucet()
        with _lock:
            spravce = _je_spravce(ucet, _nacti_uzivatele().get(ucet))
        if spravce:
            return True
        self._json(403, {"ok": False, "hlaseni": "Správu dělá jen správce."})
        return False

    def _normalizuj_ucty(self):
        with _lock:
            users = _nacti_uzivatele()
            zmena = False
            for jmeno, zaznam in users.items():
                if not isinstance(zaznam, dict):
                    continue
                if zaznam.get("typ") not in ("spravce", "uzivatel"):
                    zaznam["typ"] = "spravce" if jmeno == SPRAVCE else "uzivatel"
                    zmena = True
                if "aktivni" not in zaznam:
                    zaznam["aktivni"] = True
                    zmena = True
            if zmena:
                _uloz_uzivatele(users)

    def _proved(self, funkce):
        vysledek = funkce()
        if not isinstance(vysledek, dict):
            vysledek = {}
        self._json(200, {"ok": True, **vysledek})

    def _seznam_uctu(self):
        self._normalizuj_ucty()
        with _lock:
            users = _nacti_uzivatele()
        return {"ucty": [
            {
                "ucet": jmeno,
                "typ": "spravce" if _je_spravce(jmeno, zaznam) else "uzivatel",
                "aktivni": _ucet_aktivni(zaznam),
            }
            for jmeno, zaznam in users.items()
        ]}

    def _svazek(self, data):
        if str(data.get("potvrzeni", "")) not in SMAZANI:
            raise stroj.StrojChyba("Pro přidání disku napiš SMAZAT.")
        return stroj.vytvor_svazek(str(data.get("disk") or ""), data.get("totoznost"))

    def _smaz_disk(self, data):
        if str(data.get("potvrzeni", "")) not in SMAZANI:
            raise stroj.StrojChyba("Pro smazání disku napiš SMAZAT.")
        return stroj.smaz_disk(str(data.get("disk") or "hlavni"))

    def _odeber_disk(self, data):
        if str(data.get("potvrzeni", "")) not in ODEBRANI:
            raise stroj.StrojChyba("Pro odebrání napiš ODEBRAT.")
        return stroj.odeber_disk(str(data.get("disk") or "hlavni"), data.get("smazat") is True)

    def _format_disk(self, data):
        if str(data.get("potvrzeni", "")) not in SMAZANI:
            raise stroj.StrojChyba("Pro formát napiš SMAZAT.")
        return stroj.formatuj_disk(str(data.get("disk") or "hlavni"))

    def _odeber_raid(self, data):
        if str(data.get("potvrzeni", "")) not in ODEBRANI:
            raise stroj.StrojChyba("Pro odebrání napiš ODEBRAT.")
        return raid.odeber(data.get("smazat") is True)

    def _format_raid(self, data):
        if str(data.get("potvrzeni", "")) not in SMAZANI:
            raise stroj.StrojChyba("Pro formát napiš SMAZAT.")
        return raid.formatuj()

    def _raid(self, data):
        if str(data.get("potvrzeni", "")) not in SMAZANI:
            raise stroj.StrojChyba("Pro založení zrcadla napiš SMAZAT.")
        return raid.zaloz(data.get("disky"))

    def _novy_ucet(self, data):
        ucet = str(data.get("ucet", "")).strip().lower()
        heslo = str(data.get("heslo", ""))
        typ = str(data.get("typ") or "uzivatel").strip()
        if typ not in ("spravce", "uzivatel"):
            raise stroj.StrojChyba("Vyber správce, nebo uživatele.")
        if ucet == SPRAVCE:
            raise stroj.StrojChyba("Správce už je založený.")
        stroj.over_heslo(heslo, True)
        with _lock:
            users = _nacti_uzivatele()
            if ucet in users:
                raise stroj.StrojChyba("Takový účet už je.")
        stroj.zajisti_ucet(ucet, heslo, True)
        with _lock:
            users = _nacti_uzivatele()
            sul = secrets.token_hex(16)
            users[ucet] = {
                "sul": sul, "heslo": _hash_heslo(heslo, sul),
                "aktivni": True, "typ": typ,
            }
            _uloz_uzivatele(users)
        return self._seznam_uctu()

    def _heslo_uctu(self, data):
        ucet = str(data.get("ucet", "")).strip().lower()
        heslo = str(data.get("heslo", ""))
        stroj.over_heslo(heslo, True)
        with _lock:
            users = _nacti_uzivatele()
            if ucet not in users:
                raise stroj.StrojChyba("Účet není.")
            sul = secrets.token_hex(16)
            users[ucet]["sul"] = sul
            users[ucet]["heslo"] = _hash_heslo(heslo, sul)
            users[ucet].pop("zmenit_heslo", None)
            _uloz_uzivatele(users)
            _zrus_relace_uctu(ucet)
        stroj.zajisti_ucet(ucet, heslo, True)
        self._uplatni_stav_uctu(ucet)
        return self._seznam_uctu()

    def _uplatni_stav_uctu(self, ucet):
        with _lock:
            users = _nacti_uzivatele()
            aktivni = _ucet_aktivni(users.get(ucet))
            if not aktivni:
                _zrus_relace_uctu(ucet)
        stroj.nastav_aktivni(ucet, aktivni)

    def _upravit_ucet(self, data):
        ucet = str(data.get("ucet", "")).strip().lower()
        typ = str(data.get("typ", "")).strip()
        heslo = str(data.get("heslo") or "")
        if typ not in ("spravce", "uzivatel"):
            raise stroj.StrojChyba("Vyber správce, nebo uživatele.")
        if heslo:
            stroj.over_heslo(heslo, True)
        with _lock:
            users = _nacti_uzivatele()
            if ucet not in users:
                raise stroj.StrojChyba("Účet není.")
            soucasny = _ucet_aktivni(users[ucet])
            if "aktivni" in data:
                aktivni = data.get("aktivni") is True
            else:
                aktivni = soucasny
            je_spravce = _je_spravce(ucet, users[ucet])
            if je_spravce and soucasny and typ == "uzivatel" and _pocet_spravcu(users) <= 1:
                raise stroj.StrojChyba("Posledního správce nejde změnit na uživatele.")
            if je_spravce and soucasny and not aktivni and _pocet_spravcu(users) <= 1:
                raise stroj.StrojChyba("Posledního správce nejde vypnout.")
            users[ucet]["typ"] = typ
            users[ucet]["aktivni"] = aktivni
            _uloz_uzivatele(users)
        if heslo:
            self._heslo_uctu({"ucet": ucet, "heslo": heslo})
        self._uplatni_stav_uctu(ucet)
        return self._seznam_uctu()

    def _odeber_ucet(self, data):
        ucet = str(data.get("ucet", "")).strip().lower()
        with _lock:
            users = _nacti_uzivatele()
            if ucet not in users:
                raise stroj.StrojChyba("Účet není.")
            if (
                _je_spravce(ucet, users[ucet])
                and _ucet_aktivni(users[ucet])
                and _pocet_spravcu(users) <= 1
            ):
                raise stroj.StrojChyba("Posledního správce nejde odebrat.")
        stroj.smaz_ucet(ucet)
        with _lock:
            users = _nacti_uzivatele()
            users.pop(ucet, None)
            _uloz_uzivatele(users)
            _zrus_relace_uctu(ucet)
        return self._seznam_uctu()

    def _zmena_hesla(self, data):
        ucet = self._ucet()
        if not ucet:
            self._json(401, {"ok": False, "hlaseni": "Nejsi přihlášen."})
            return
        heslo = data.get("heslo")
        znovu = data.get("znovu")
        chyba = _chyba_prvniho_hesla(heslo)
        if chyba:
            self._json(400, {"ok": False, "hlaseni": chyba})
            return
        if heslo != znovu:
            self._json(400, {"ok": False, "hlaseni": "Hesla se neshodují."})
            return
        try:
            stroj.over_heslo(heslo, True)
        except stroj.StrojChyba as chyba:
            self._json(400, {"ok": False, "hlaseni": str(chyba)})
            return
        token = _token_z_cookie(self.headers.get("Cookie"))
        with _lock:
            users = _nacti_uzivatele()
            zaznam = users.get(ucet)
            if not _musi_zmenit_heslo(zaznam):
                self._json(400, {"ok": False, "hlaseni": "Heslo už je změněné."})
                return
            sul = secrets.token_hex(16)
            zaznam["sul"] = sul
            zaznam["heslo"] = _hash_heslo(heslo, sul)
            zaznam.pop("zmenit_heslo", None)
            users[ucet] = zaznam
            _uloz_uzivatele(users)
            _zrus_relace_uctu(ucet, token)
        try:
            stroj.zajisti_ucet(ucet, heslo, True)
        except stroj.StrojChyba:
            pass
        _zapis("zmena hesla " + ucet)
        self._json(200, {"ok": True, "ucet": ucet, "dar": _dar_pri_vstupu(ucet)})

    def _prihlaseni(self, data):
        _zajisti_vychoziho_spravce()
        ucet = str(data.get("ucet", "")).strip().lower()
        heslo = str(data.get("heslo", ""))
        ip = self.client_address[0] if self.client_address else ""
        self._normalizuj_ucty()
        with _lock:
            if _prihlaseni_ceka(ip, ucet):
                _zapis("prihlaseni zamek " + (ucet or "-") + " " + (ip or "-"))
                self._json(429, {"ok": False, "hlaseni": "Příliš mnoho pokusů. Zkus to za 15 minut."})
                return
            users = _nacti_uzivatele()
            zaznam = users.get(ucet)
            platne = False
            if zaznam and zaznam.get("sul") and zaznam.get("heslo"):
                nove = _hash_heslo(heslo, zaznam["sul"])
                if hmac.compare_digest(zaznam["heslo"], nove):
                    platne = True
                elif hmac.compare_digest(zaznam["heslo"], _stare_heslo(heslo, zaznam["sul"])):
                    platne = True
                    zaznam["heslo"] = nove
                    users[ucet] = zaznam
                    _uloz_uzivatele(users)
            if platne and not _ucet_aktivni(zaznam):
                platne = False
            token = secrets.token_urlsafe(32) if platne else ""
            if platne:
                _vynuluj_neuspech(ip, ucet)
                _uloz_relaci(token, ucet)
            else:
                _spocitej_neuspech(ip, ucet)
        if not platne:
            _zapis("prihlaseni neuspech " + (ucet or "-") + " " + (ip or "-"))
            self._json(401, {"ok": False, "hlaseni": "Účet nebo heslo nesedí."})
            return
        _zapis("prihlaseni " + ucet + " " + (ip or "-"))
        if not _obnova_ceka:
            try:
                stroj.zajisti_ucet(ucet, heslo)
            except stroj.StrojChyba:
                pass
        zmenit = _musi_zmenit_heslo(zaznam)
        self._json(
            200,
            {
                "ok": True, "ucet": ucet,
                "dar": False if zmenit or _obnova_ceka else _dar_pri_vstupu(ucet),
                "zmenit_heslo": zmenit,
            },
            _cookie(token, RELACE),
        )


def _dar_pri_vstupu(ucet):
    try:
        with _lock:
            spravce = _je_spravce(ucet, _nacti_uzivatele().get(ucet))
    except Exception:
        spravce = ucet == SPRAVCE
    if not spravce:
        return False
    try:
        return dar.losuj()
    except Exception:
        return False


class Presmerovani(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, fmt, *args):
        return

    def _kam(self):
        host = (self.headers.get("Host") or "").strip()
        if host.endswith(":80"):
            host = host[:-3]
        if not host:
            host = self.headers.get("Host") or "127.0.0.1"
        self.send_response(301)
        self.send_header("Location", "https://" + host + self.path)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self._kam()

    def do_POST(self):
        self._kam()

    def do_HEAD(self):
        self._kam()


def _nahraj_certifikat():
    global _ssl_kontext
    zajisti_certifikat()
    kontext = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    kontext.minimum_version = ssl.TLSVersion.TLSv1_2
    kontext.load_cert_chain(str(CERT), str(KLIC_CERT))
    with _ssl_zamek:
        _ssl_kontext = kontext
    return kontext


def _obnov_certifikat_za_behu():
    if not zajisti_certifikat():
        return
    kontext = _nahraj_certifikat()
    if _https_server is not None:
        _https_server.socket.context = kontext
    try:
        stroj.obnov_ftp_po_certifikatu()
    except Exception:
        pass


def _po_siti(funkce):
    vysledek = funkce()
    try:
        _obnov_certifikat_za_behu()
    except Exception:
        pass
    return vysledek


def _hlidej_certifikat(server):
    while True:
        time.sleep(20)
        try:
            if not pomoc.potrebuje_pomoc():
                with _zapisovy_zamek:
                    zaloha.aktivuj_certifikat()
                    zaloha.dokoncit_obnovu()
            _obnov_certifikat_za_behu()
        except Exception:
            pass


def main():
    global _obnova_ceka
    try:
        _obnova_ceka = zaloha.ceka_na_restart()
    except stroj.StrojChyba:
        pass
    if not pomoc.potrebuje_pomoc():
        try:
            zaloha.aktivuj_certifikat()
            raid.uklid_odebrane()
        except Exception:
            pass
        try:
            stroj.zajisti_ssh_zakaz()
        except Exception:
            pass
    _zajisti_vychoziho_spravce()
    try:
        stroj.slozky()
    except Exception:
        pass
    if USERS.exists():
        try:
            USERS.chmod(0o600)
            DATA.chmod(0o700)
        except OSError:
            pass
    global _https_server
    kontext = _nahraj_certifikat()
    ThreadingHTTPServer.allow_reuse_address = True
    ThreadingHTTPServer.daemon_threads = True
    http = ThreadingHTTPServer(("0.0.0.0", PORT_HTTP), Presmerovani)
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.socket = kontext.wrap_socket(server.socket, server_side=True)
    _https_server = server
    threading.Thread(target=http.serve_forever, daemon=True).start()
    threading.Thread(target=_hlidej_certifikat, args=(server,), daemon=True).start()
    print(f"PISM port {PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
