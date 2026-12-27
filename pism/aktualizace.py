# -*- coding: utf-8 -*-
"""PISM: kontrola novější verze a její výměna."""

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import stroj

VERZE_URL = "https://raw.githubusercontent.com/grosiln/pism/main/verze.txt"
PODPIS_URL = "https://raw.githubusercontent.com/grosiln/pism/main/verze.sig"
ARCHIV_URL = "https://github.com/grosiln/pism/archive/refs/heads/main.tar.gz"
KLIC = Path(__file__).resolve().parent / "pism.pub"
KORENOVA = Path(__file__).resolve().parent
ZALOHA = KORENOVA.parent / "pism-zaloha"
PAMET = stroj.DATA / "aktualizace.json"
KLID = 24 * 3600
MEZ = 30_000_000
SOUBORY = (
    "aktualizace.py",
    "server.py",
    "stroj.py",
    "raid.py",
    "dar.py",
    "napoveda.py",
    "cas.py",
    "sdileni.py",
    "sit.py",
    "vetrak.py",
    "pism-sit",
    "pism.service",
    "pism-pomoc.service",
    "pism-web.service",
    "pism-vetrak.service",
    "pism-sit.service",
    "pomoc.py",
    "zaloha.py",
    "pism.pub",
    "grosistudio-logo.png",
)
WEB = ("index.html", "app.js", "style.css", "preklad.js")
STARE = ("licence.py", "licence_klic.py")
LICENCE = "GrosiStudia License"
_zamek = threading.Lock()


def _cislo(text):
    casti = []
    for kus in str(text or "").strip().split("."):
        if not kus.isdigit():
            return None
        casti.append(int(kus))
    return tuple(casti) if casti else None


def _novejsi(vzdalena, mistni):
    vzdalene = _cislo(vzdalena)
    mistni_cislo = _cislo(mistni)
    if not vzdalene or not mistni_cislo:
        return False
    delka = max(len(vzdalene), len(mistni_cislo))
    vzdalene = vzdalene + (0,) * (delka - len(vzdalene))
    mistni_cislo = mistni_cislo + (0,) * (delka - len(mistni_cislo))
    return vzdalene > mistni_cislo


def _nacti():
    try:
        data = json.loads(PAMET.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _uloz(data):
    stroj.DATA.mkdir(parents=True, exist_ok=True)
    PAMET.write_text(json.dumps(data), encoding="utf-8")


def _otisk_souboru(cesta):
    soucet = hashlib.sha256()
    with Path(cesta).open("rb") as soubor:
        while True:
            kus = soubor.read(65536)
            if not kus:
                break
            soucet.update(kus)
    return soucet.hexdigest()


def _over_podpis(data, podpis):
    if not KLIC.is_file() or not data or not podpis:
        raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
    with tempfile.TemporaryDirectory() as tmp:
        koren = Path(tmp)
        obsah = koren / "obsah"
        sig = koren / "podpis"
        obsah.write_bytes(data)
        sig.write_bytes(podpis)
        beh = subprocess.run(
            [
                "openssl", "dgst", "-sha256", "-verify", str(KLIC),
                "-signature", str(sig), str(obsah),
            ],
            capture_output=True,
            text=True,
        )
    if beh.returncode != 0:
        raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")


def _over_otisk(koren):
    otisk = koren / "otisk.txt"
    podpis = koren / "otisk.sig"
    if not otisk.is_file() or not podpis.is_file():
        raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
    _over_podpis(otisk.read_bytes(), podpis.read_bytes())
    radky = otisk.read_text(encoding="utf-8").splitlines()
    nalezene = set()
    for radek in radky:
        radek = radek.strip()
        if not radek or radek.startswith("#"):
            continue
        casti = radek.split(None, 1)
        if len(casti) != 2:
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
        ocekavany, jmeno = casti
        jmeno = jmeno.strip().lstrip("*")
        if not _zustane_uvnitr(koren, jmeno):
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
        cesta = koren / jmeno
        if not cesta.is_file() or _otisk_souboru(cesta) != ocekavany:
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
        nalezene.add(jmeno.replace("\\", "/"))
    vetev = stroj.slozka_programu()
    povinne = ["verze.txt", LICENCE]
    for jmeno in SOUBORY:
        if (koren / vetev / jmeno).is_file():
            povinne.append(f"{vetev}/{jmeno}")
    for jmeno in WEB:
        povinne.append(f"{vetev}/web/{jmeno}")
    for jmeno in povinne:
        if jmeno not in nalezene:
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")


def _stahni(url, cas):
    pozadavek = urllib.request.Request(url, headers={"User-Agent": "PISM"})
    with urllib.request.urlopen(pozadavek, timeout=cas) as odpoved:
        data = odpoved.read(MEZ + 1)
    if len(data) > MEZ:
        raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
    return data


def vzdalena():
    with _zamek:
        cache = _nacti()
        ted = time.time()
        ulozena = str(cache.get("vzdalena") or "").strip()
        try:
            kontrola = float(cache.get("kontrola") or 0)
        except (TypeError, ValueError):
            kontrola = 0
        if ulozena and ted - kontrola < KLID:
            return ulozena
        try:
            raw = _stahni(VERZE_URL, 8)
            podpis = _stahni(PODPIS_URL, 8)
            _over_podpis(raw, podpis)
            text = raw.decode("utf-8", "replace")
        except Exception:
            return ulozena
        radek = text.strip().splitlines()
        nova = radek[0].strip() if radek else ""
        if not _cislo(nova):
            return ulozena
        _uloz({"kontrola": ted, "vzdalena": nova})
        return nova


def je_novejsi():
    try:
        return _novejsi(vzdalena(), stroj.VERZE)
    except Exception:
        return False


def polozky(zaklad):
    seznam = list(zaklad)
    if je_novejsi():
        seznam.insert(0, {"id": "aktualizace", "nazev": "Aktualizace PISM"})
    return seznam


def texty():
    nova = ""
    try:
        nova = vzdalena()
    except Exception:
        nova = ""
    vety = ["Je novější PISM."]
    if nova:
        vety.append(f"Teď je {stroj.VERZE}. Nová je {nova}.")
    vety.append("Účty, složky, disky, zrcadlo i síť zůstanou.")
    return {"vety": vety, "lze": _novejsi(nova, stroj.VERZE), "nova": nova}


def _kopiruj(zdroj, cil, licence=None):
    cil.mkdir(parents=True, exist_ok=True)
    (cil / "web").mkdir(exist_ok=True)
    for jmeno in SOUBORY:
        odkud = zdroj / jmeno
        if odkud.is_file():
            shutil.copy2(odkud, cil / jmeno)
    for jmeno in WEB:
        shutil.copy2(zdroj / "web" / jmeno, cil / "web" / jmeno)
    soubor_licence = licence if licence is not None else zdroj / LICENCE
    if soubor_licence.is_file():
        shutil.copy2(soubor_licence, cil / LICENCE)
    else:
        (cil / LICENCE).unlink(missing_ok=True)
    sit = cil / "pism-sit"
    if sit.is_file():
        sit.chmod(0o755)


def _zalohuj_stare():
    ZALOHA.mkdir(parents=True, exist_ok=True)
    for jmeno in STARE:
        odkud = KORENOVA / jmeno
        kam = ZALOHA / jmeno
        if odkud.is_file():
            shutil.copy2(odkud, kam)
        elif kam.is_file():
            kam.unlink()


def _smaz_stare(koren):
    for jmeno in STARE:
        cesta = koren / jmeno
        if cesta.is_file():
            cesta.unlink()


def _vrat_stare():
    for jmeno in STARE:
        odkud = ZALOHA / jmeno
        kam = KORENOVA / jmeno
        if odkud.is_file():
            shutil.copy2(odkud, kam)
        elif kam.is_file():
            kam.unlink()


def _verze_archivu(koren):
    soubor = koren.parent / "verze.txt"
    try:
        radek = soubor.read_text(encoding="utf-8").strip().splitlines()[0].strip()
    except (OSError, IndexError):
        radek = ""
    text = (koren / "stroj.py").read_text(encoding="utf-8")
    nalez = re.search(r'(?m)^VERZE = "([^"]+)"', text)
    ve_stroji = nalez.group(1) if nalez else ""
    if not radek or radek != ve_stroji:
        raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
    return radek


def _preloz(koren):
    prikazy = [sys.executable, "-m", "py_compile"]
    for jmeno in SOUBORY:
        if jmeno.endswith(".py") and (koren / jmeno).is_file():
            prikazy.append(str(koren / jmeno))
    beh = subprocess.run(prikazy, capture_output=True, text=True)
    if beh.returncode != 0:
        raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")


def _zajisti_ucet_webu():
    subprocess.run(["groupadd", "-f", "--system", "pism-web"], capture_output=True)
    if subprocess.run(["id", "pism-web"], capture_output=True).returncode != 0:
        subprocess.run(
            [
                "useradd", "--system", "--gid", "pism-web",
                "--home", "/var/lib/pism", "--shell", "/usr/sbin/nologin", "pism-web",
            ],
            capture_output=True,
        )


def _jednotky(zdroj):
    cil = Path("/etc/systemd/system")
    if not cil.is_dir():
        return
    _zajisti_ucet_webu()
    jmena = ["pism-pomoc.service", "pism.service", "pism-sit.service"]
    if stroj.je_podporovany_vetrak() and (zdroj / "pism-vetrak.service").is_file():
        jmena.append("pism-vetrak.service")
    else:
        subprocess.run(["systemctl", "disable", "--now", "pism-vetrak.service"], capture_output=True)
    for jmeno in jmena:
        odkud = zdroj / jmeno
        if odkud.is_file():
            shutil.copy2(odkud, cil / jmeno)
    web = zdroj / "pism-web.service"
    if web.is_file() and (zdroj / "pomoc.py").is_file() and (zdroj / "pism-pomoc.service").is_file():
        shutil.copy2(web, cil / "pism.service")
    sit = zdroj / "pism-sit"
    if sit.is_file():
        shutil.copy2(sit, Path("/usr/local/sbin/pism-sit"))
        Path("/usr/local/sbin/pism-sit").chmod(0o755)
        dispatcher = Path("/etc/NetworkManager/dispatcher.d")
        if dispatcher.is_dir():
            shutil.copy2(sit, dispatcher / "99-pism-sit")
            (dispatcher / "99-pism-sit").chmod(0o755)
    subprocess.run(["systemctl", "daemon-reload"], capture_output=True)
    subprocess.run(["systemctl", "enable", "--now", "pism-pomoc.service"], capture_output=True)


def _hlidac():
    ZALOHA.mkdir(parents=True, exist_ok=True)
    radky = [
        "#!/bin/bash",
        "if curl -kfsS --max-time 5 https://127.0.0.1/api/stav >/dev/null; then exit 0; fi",
    ]
    for jmeno in SOUBORY:
        radky.append(
            f'[ -f "{ZALOHA / jmeno}" ] && cp "{ZALOHA / jmeno}" "{KORENOVA / jmeno}"'
        )
    for jmeno in (*STARE, LICENCE):
        radky.append(
            f'if [ -f "{ZALOHA / jmeno}" ]; then cp "{ZALOHA / jmeno}" "{KORENOVA / jmeno}"; else rm -f "{KORENOVA / jmeno}"; fi'
        )
    radky.append(f'mkdir -p "{KORENOVA / "web"}"')
    for jmeno in WEB:
        radky.append(
            f'[ -f "{ZALOHA / "web" / jmeno}" ] && cp "{ZALOHA / "web" / jmeno}" "{KORENOVA / "web" / jmeno}"'
        )
    radky += [
        "systemctl daemon-reload",
        f'[ -f "{ZALOHA / "pism-pomoc.service"}" ] && cp "{ZALOHA / "pism-pomoc.service"}" /etc/systemd/system/pism-pomoc.service',
        f'[ -f "{ZALOHA / "pism.service"}" ] && cp "{ZALOHA / "pism.service"}" /etc/systemd/system/pism.service',
        f'[ -f "{ZALOHA / "pism-sit.service"}" ] && cp "{ZALOHA / "pism-sit.service"}" /etc/systemd/system/pism-sit.service',
        "systemctl daemon-reload",
        "systemctl restart pism-pomoc.service",
        "systemctl restart pism.service",
        "exit 0",
        "",
    ]
    cil = ZALOHA / "hlidac.sh"
    cil.write_text("\n".join(radky), encoding="utf-8")
    cil.chmod(0o755)
    return cil


def _zustane_uvnitr(cil, jmeno):
    if not jmeno or jmeno.startswith(("/", "\\")) or ":" in jmeno.split("/", 1)[0]:
        return False
    koren = cil.resolve()
    try:
        (koren / jmeno).resolve().relative_to(koren)
    except ValueError:
        return False
    return True


def _rozbal(archiv, cil):
    if not hasattr(tarfile, "data_filter"):
        raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
    with tarfile.open(archiv, "r:gz") as balicek:
        for polozka in balicek.getmembers():
            if polozka.issym() or polozka.islnk() or not _zustane_uvnitr(cil, polozka.name):
                raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
        balicek.extractall(cil, filter="data")
    koren = cil.resolve()
    for cesta in cil.rglob("*"):
        if cesta.is_symlink():
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
        try:
            cesta.resolve().relative_to(koren)
        except ValueError as chyba:
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.") from chyba


def proved():
    if not je_novejsi():
        raise stroj.StrojChyba("Novější PISM není.")
    with tempfile.TemporaryDirectory() as tmp:
        koren_tmp = Path(tmp)
        archiv = koren_tmp / "pism.tar.gz"
        try:
            archiv.write_bytes(_stahni(ARCHIV_URL, 120))
            _rozbal(archiv, koren_tmp)
        except stroj.StrojChyba:
            raise
        except Exception as chyba:
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.") from chyba
        nalezene = list(koren_tmp.glob(f"pism-*/{stroj.slozka_programu()}/server.py"))
        if len(nalezene) != 1:
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.")
        zdroj = nalezene[0].parent
        _over_otisk(zdroj.parent)
        nova = _verze_archivu(zdroj)
        if not _novejsi(nova, stroj.VERZE):
            raise stroj.StrojChyba("Novější PISM není.")
        _preloz(zdroj)
        if (zdroj / "zaloha.py").is_file():
            try:
                subprocess.run(["/usr/bin/python3", "-c", "import cryptography"], check=True, capture_output=True)
            except subprocess.CalledProcessError:
                stroj._balicek("python3-cryptography")
        _kopiruj(KORENOVA, ZALOHA)
        _zalohuj_stare()
        try:
            _kopiruj(zdroj, KORENOVA, licence=zdroj.parent / LICENCE)
            _smaz_stare(KORENOVA)
            _jednotky(KORENOVA)
        except Exception as chyba:
            _kopiruj(ZALOHA, KORENOVA)
            _vrat_stare()
            _jednotky(ZALOHA)
            raise stroj.StrojChyba("Aktualizace se nepovedla. Tahle verze zůstala.") from chyba
    hlidac = _hlidac()
    stroj._beh(
        ["systemd-run", "--on-active=3s", "--collect", "systemctl", "restart", "pism-pomoc.service", "pism.service"],
        cas=20,
    )
    stroj._beh(
        ["systemd-run", "--on-active=25s", "--collect", "bash", str(hlidac)],
        cas=20,
    )
    return {}
