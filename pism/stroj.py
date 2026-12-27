# -*- coding: utf-8 -*-
"""PISM: síť, disky, účty a informace o systému."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

VERZE = "1.7"
VYSTAVENO = "27. 12. 2026"
MISTO = Path("/srv/pism")
SLOZKY_DIR = MISTO / "slozky"
DALSI_KOREN = Path("/srv/pism-dalsi")
ZNACKA_DALSI = "PISMDISK"
ZNACKA_PRIPOJENEHO = "# pism-dalsi-pripojeny"
VETEV = "arm"
KORENOVA = Path(__file__).resolve().parent
DATA = Path("/var/lib/pism") if KORENOVA == Path("/opt/pism") else KORENOVA / "data"
SOUBOR_SLOZEK = DATA / "slozky.json"
SOUBOR_MIMO = DATA / "mimo.json"
SMB = Path("/etc/samba/pism.conf")
SMB_HLAVNI = Path("/etc/samba/smb.conf")
FSTAB = Path("/etc/fstab")
HOSTS = Path("/etc/hosts")
SKUPINA = "pism"
ZAKAZANE = {"pi", "root", "www-data", "nobody"}
JMENO_UCTU = re.compile(r"^[a-z][a-z0-9]{1,20}$")
JMENO_SLOZKY = re.compile(r"^[a-z][a-z0-9]{1,20}$")
JMENO_ZARIZENI = re.compile(r"^[a-z0-9]([a-z0-9-]{0,30}[a-z0-9])?$")
JMENO_DISKU = re.compile(r"^(?:sd[a-z]+|nvme[0-9]+n[0-9]+|mmcblk[0-9]+)$")
JMENO_BLOKU = re.compile(r"^(?:sd[a-z]+\d*|nvme[0-9]+n[0-9]+(?:p[0-9]+)?|mmcblk[0-9]+(?:p[0-9]+)?)$")
CIZI_VRSTVA = {"LVM2_member", "zfs_member", "zfs", "crypto_LUKS"}


class StrojChyba(Exception):
    pass


def _beh(prikaz, vstup=None, cas=60, prostredi=None):
    try:
        prostredi_beh = os.environ.copy()
        if prostredi:
            prostredi_beh.update(prostredi)
        return subprocess.run(
            prikaz,
            input=vstup,
            text=True,
            capture_output=True,
            timeout=cas,
            check=True,
            env=prostredi_beh,
        )
    except subprocess.CalledProcessError as chyba:
        text = (chyba.stderr or chyba.stdout or "").strip()
        raise StrojChyba(text or "Příkaz se nepovedl.") from chyba
    except subprocess.TimeoutExpired as chyba:
        raise StrojChyba("Stroj nestihl příkaz včas.") from chyba


def _skupina():
    _beh(["groupadd", "-f", SKUPINA])


SSH_ZAKAZ = Path("/etc/ssh/sshd_config.d/pism.conf")
SSH_TEXT = "# pism\nDenyGroups pism\n"


def zajisti_ssh_zakaz():
    if not Path("/etc/ssh").is_dir():
        return
    zmena = False
    try:
        SSH_ZAKAZ.parent.mkdir(parents=True, exist_ok=True)
        if not SSH_ZAKAZ.is_file() or SSH_ZAKAZ.read_text(encoding="utf-8") != SSH_TEXT:
            SSH_ZAKAZ.write_text(SSH_TEXT, encoding="utf-8")
            SSH_ZAKAZ.chmod(0o644)
            zmena = True
        hlavni = Path("/etc/ssh/sshd_config")
        if hlavni.is_file():
            text = hlavni.read_text(encoding="utf-8", errors="replace")
            if "sshd_config.d" not in text and "DenyGroups pism" not in text:
                with hlavni.open("a", encoding="utf-8") as soubor:
                    soubor.write("\n# pism\nDenyGroups pism\n")
                zmena = True
        if zmena and _jednotka_bezi("ssh"):
            subprocess.run(["systemctl", "reload", "ssh"], capture_output=True)
    except OSError:
        pass


def _lidske(bajty):
    hodnota = float(bajty)
    for jednotka in ("B", "KB", "MB", "GB", "TB"):
        if hodnota < 1024 or jednotka == "TB":
            if jednotka == "B":
                return f"{int(hodnota)} {jednotka}"
            return f"{hodnota:.1f} {jednotka}"
        hodnota /= 1024
    return f"{bajty} B"


def _blokova():
    sloupce = (
        "NAME,SIZE,TYPE,TRAN,MODEL,MOUNTPOINT,MOUNTPOINTS,FSTYPE,LABEL,UUID,SERIAL,WWN",
        "NAME,SIZE,TYPE,TRAN,MODEL,MOUNTPOINT,FSTYPE,LABEL,UUID,SERIAL,WWN",
        "NAME,SIZE,TYPE,TRAN,MODEL,MOUNTPOINT,FSTYPE,LABEL,UUID,SERIAL",
        "NAME,SIZE,TYPE,TRAN,MODEL,MOUNTPOINT,FSTYPE,LABEL,UUID",
    )
    posledni = None
    for sloupec in sloupce:
        try:
            text = _beh(["lsblk", "-J", "-b", "-o", sloupec]).stdout
        except StrojChyba as chyba:
            posledni = chyba
            continue
        try:
            return json.loads(text).get("blockdevices", [])
        except json.JSONDecodeError as chyba:
            posledni = chyba
    if isinstance(posledni, StrojChyba):
        raise posledni
    raise StrojChyba("Disky se nepodařilo přečíst.")


def _je_jmeno_disku(jmeno):
    return bool(JMENO_DISKU.fullmatch(str(jmeno or "")))


def _popis_pripojeni(tran):
    text = str(tran or "").strip().lower()
    nazvy = {"usb": "USB", "sata": "SATA", "ata": "SATA", "nvme": "NVMe", "sas": "SAS", "mmc": "eMMC", "ide": "IDE"}
    if not text:
        return "neznámé"
    if text == "mmc" and VETEV == "arm" and "Raspberry Pi" in _model_stroje():
        return "SD karta"
    return nazvy.get(text, text)


def _nacti_swapy():
    nalezene = set()
    try:
        radky = Path("/proc/swaps").read_text(encoding="utf-8").splitlines()[1:]
    except OSError:
        return nalezene
    for radek in radky:
        casti = radek.split()
        if casti:
            nalezene.add(casti[0])
    return nalezene


def _model_stroje():
    try:
        text = Path("/proc/device-tree/model").read_bytes().split(b"\0", 1)[0].decode().strip()
        if text:
            return text
    except OSError:
        pass
    for cesta in ("/sys/class/dmi/id/product_name", "/sys/class/dmi/id/sys_vendor"):
        try:
            text = Path(cesta).read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if text and text.lower() not in {"to be filled by o.e.m.", "default string", "system manufacturer"}:
            return text
    return ""


def znacka_stroje():
    if VETEV == "pc":
        return "PC"
    model = _model_stroje()
    if "Raspberry Pi 5" in model:
        return "PI5"
    if "Raspberry Pi 4" in model:
        return "PI4"
    if "Raspberry Pi" in model:
        return "PI"
    return "ARM"


def je_podporovany_vetrak():
    return VETEV == "arm" and "Raspberry Pi 4" in _model_stroje()


PINY_VETRAKU = (
    3, 5, 7, 8, 10, 11, 12, 13, 15, 16, 18, 19, 21, 22, 23, 24, 26,
    29, 31, 32, 33, 35, 36, 37, 38, 40,
)
SOUBOR_VETRAKU = DATA / "vetrak.json"
STAV_VETRAKU = Path("/run/pism-vetrak")
VYKONY_KRIVKY_VETRAKU = (*range(0, 80, 10), 75, 80, 90, 100)
VYCHOZI_KRIVKA = (
    {"teplota": 40, "procent": 30},
    {"teplota": 50, "procent": 50},
    {"teplota": 60, "procent": 75},
    {"teplota": 70, "procent": 100},
)


def _vychozi_vetrak():
    return {
        "pin": 8,
        "rezim": "krivka",
        "procent": 70,
        "krivka": [dict(krok) for krok in VYCHOZI_KRIVKA],
    }


def _nacti_vetrak():
    vychozi = _vychozi_vetrak()
    if not SOUBOR_VETRAKU.is_file():
        return vychozi
    try:
        data = json.loads(SOUBOR_VETRAKU.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return vychozi
    if not isinstance(data, dict):
        return vychozi
    pin = data.get("pin")
    rezim = str(data.get("rezim") or "")
    procent = data.get("procent")
    krivka = data.get("krivka")
    if pin in PINY_VETRAKU:
        vychozi["pin"] = pin
    if rezim in ("rucne", "krivka"):
        vychozi["rezim"] = rezim
    if isinstance(procent, int) and procent in range(0, 101, 10):
        vychozi["procent"] = procent
    if isinstance(krivka, list) and krivka:
        kroky = []
        for krok in krivka:
            if not isinstance(krok, dict):
                continue
            try:
                teplota = int(krok.get("teplota"))
                vykon = int(krok.get("procent"))
            except (TypeError, ValueError):
                continue
            if 20 <= teplota <= 90 and vykon in VYKONY_KRIVKY_VETRAKU:
                kroky.append({"teplota": teplota, "procent": vykon})
        if kroky:
            vychozi["krivka"] = sorted(kroky, key=lambda krok: krok["teplota"])
    return vychozi


def _stav_behu_vetraku():
    try:
        casti = STAV_VETRAKU.read_text(encoding="ascii").split()
        teplota = casti[0] if casti else ""
        procent = int(casti[1]) if len(casti) > 1 else 0
        return teplota, procent
    except (OSError, ValueError, IndexError):
        return "", 0


def vetrak_stav():
    if not je_podporovany_vetrak():
        raise StrojChyba("Na tomto zařízení není dostupné.")
    nastaveni = _nacti_vetrak()
    teplota, procent = _stav_behu_vetraku()
    return {
        "pin": nastaveni["pin"],
        "piny": list(PINY_VETRAKU),
        "vykony_krivky": list(VYKONY_KRIVKY_VETRAKU),
        "rezim": nastaveni["rezim"],
        "procent": nastaveni["procent"],
        "krivka": nastaveni["krivka"],
        "teplota": teplota,
        "ted": procent,
    }


def nastav_vetrak(pin, rezim, procent, krivka):
    if not je_podporovany_vetrak():
        raise StrojChyba("Na tomto zařízení není dostupné.")
    try:
        pin = int(pin)
        procent = int(procent)
    except (TypeError, ValueError):
        raise StrojChyba("Nastavení větráku není platné.")
    rezim = str(rezim or "")
    if pin not in PINY_VETRAKU:
        raise StrojChyba("Tenhle pin pro větrák nejde použít.")
    if rezim not in ("rucne", "krivka"):
        raise StrojChyba("Vyber ruční ovládání, nebo křivku.")
    if procent not in range(0, 101, 10):
        raise StrojChyba("Otáčky jdou nastavit po 10 %.")
    kroky = []
    videne = set()
    if not isinstance(krivka, list) or not krivka:
        raise StrojChyba("Křivka musí mít aspoň jeden stupeň.")
    for krok in krivka:
        if not isinstance(krok, dict):
            raise StrojChyba("Křivka není platná.")
        try:
            teplota = int(krok.get("teplota"))
            vykon = int(krok.get("procent"))
        except (TypeError, ValueError):
            raise StrojChyba("Křivka není platná.")
        if teplota < 20 or teplota > 90:
            raise StrojChyba("Teplota v křivce má být od 20 do 90 °C.")
        if vykon not in VYKONY_KRIVKY_VETRAKU:
            raise StrojChyba("Křivka není platná.")
        if teplota in videne:
            raise StrojChyba("Každý stupeň křivky musí mít jinou teplotu.")
        videne.add(teplota)
        kroky.append({"teplota": teplota, "procent": vykon})
    kroky.sort(key=lambda krok: krok["teplota"])
    DATA.mkdir(parents=True, exist_ok=True)
    SOUBOR_VETRAKU.write_text(
        json.dumps({"pin": pin, "rezim": rezim, "procent": procent, "krivka": kroky}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return vetrak_stav()


def slozka_programu():
    return "pism" if VETEV == "arm" else "pism-x86-64"


def _potomci(zarizeni):
    nalezene = []

    def chod(polozka):
        nalezene.append(polozka)
        for dite in polozka.get("children") or []:
            chod(dite)

    chod(zarizeni)
    return nalezene


def _je_system(zarizeni, swapy=None):
    if swapy is None:
        swapy = _nacti_swapy()
    for dite in _potomci(zarizeni):
        if any(misto in {"/", "/boot"} or misto.startswith("/boot/") for misto in _pripoje_bloku(dite)):
            return True
        if str(dite.get("fstype") or "") == "swap":
            return True
        jmeno = str(dite.get("name") or "")
        if jmeno and f"/dev/{jmeno}" in swapy:
            return True
    return False


def _ma_chraneny_pripoj(zarizeni):
    for dite in _potomci(zarizeni):
        for misto in _pripoje_bloku(dite):
            if misto in {"/", "/boot", "/home", "/usr", "/var", "/etc"}:
                return True
            if misto.startswith(("/boot/", "/home/", "/usr/", "/var/", "/etc/")):
                return True
            if misto == "/srv" or (misto.startswith("/srv/") and not misto.startswith("/srv/pism")):
                return True
    return False


def _ma_cizi_vrstvu(zarizeni):
    for dite in _potomci(zarizeni):
        if str(dite.get("fstype") or "") in CIZI_VRSTVA:
            return True
        typ = str(dite.get("type") or "")
        if typ.startswith(("lvm", "crypt", "dm")):
            return True
    return False


def _vhodny_kandidat(disk, swapy=None):
    if disk.get("type") != "disk" or not _je_jmeno_disku(disk.get("name")):
        return False
    if _je_system(disk, swapy) or _ma_chraneny_pripoj(disk) or _ma_cizi_vrstvu(disk):
        return False
    try:
        return int(disk.get("size") or 0) > 0
    except (TypeError, ValueError):
        return False


def _totoznost(disk):
    return (
        str(disk.get("name") or ""),
        str(disk.get("serial") or "").strip(),
        str(disk.get("wwn") or "").strip(),
        str(disk.get("size") or ""),
    )


def _znovu_ten_disk(disk):
    jmeno = str(disk.get("name") or "")
    if not _je_jmeno_disku(jmeno):
        raise StrojChyba("Disk nejde poznat.")
    if _je_system(disk) or _ma_cizi_vrstvu(disk):
        raise StrojChyba("Systémový disk se nemaže.")
    znacka = _totoznost(disk)
    novy = _blok_podle_jmena(jmeno)
    if _totoznost(novy) != znacka or _je_system(novy) or _ma_cizi_vrstvu(novy):
        raise StrojChyba("Disk se mezitím změnil. Nic se nesmazalo.")
    return novy


def _ma_svazek_pism(disk):
    for dite in _potomci(disk):
        if (dite.get("label") or "") == "PISM" and (dite.get("mountpoint") or "") == str(MISTO):
            return True
    return False


def _datovy():
    se_svazkem = [
        polozka for polozka in _blokova()
        if polozka.get("type") == "disk" and not _je_system(polozka) and _ma_svazek_pism(polozka)
    ]
    if len(se_svazkem) == 1:
        return se_svazkem[0]
    if len(se_svazkem) > 1:
        raise StrojChyba("Je připojených víc disků se svazkem PISM. Nech zapojený jen jeden.")
    raise StrojChyba("Není datový disk.")


def _cesta_disku(jmeno):
    if not JMENO_BLOKU.fullmatch(str(jmeno or "")):
        raise StrojChyba("Disk nejde poznat.")
    return Path("/dev") / jmeno


def _oddil(disk):
    jmeno = disk["name"]
    if jmeno[-1].isdigit():
        return f"/dev/{jmeno}p1"
    return f"/dev/{jmeno}1"


def _odpoj(misto):
    if not misto or not Path(misto).is_mount():
        return
    if misto == str(MISTO):
        _beh(["umount", misto])
        return
    chranene = {"/", "/boot", "/boot/firmware", "/home", "/usr", "/var", "/etc", "/srv"}
    if misto in chranene or misto.startswith("/boot/"):
        raise StrojChyba("Systémový disk se nemaže.")
    if str(misto).startswith(str(DALSI_KOREN) + "/") or misto == "/srv/pism-zrcadlo":
        _beh(["umount", misto])
        return
    if not (misto.startswith("/mnt/") or misto.startswith("/media/") or misto.startswith("/run/media/")):
        raise StrojChyba("Disk je připojený na nečekaném místě. Nechávám ho být.")
    _beh(["umount", misto])


def _pockej_na_oddil(cesta, oddil):
    subprocess.run(["udevadm", "settle"], timeout=20, check=False)
    if Path(oddil).exists():
        return
    try:
        subprocess.run(["partx", "-u", cesta], timeout=20, check=False)
    except FileNotFoundError:
        pass
    subprocess.run(["udevadm", "settle"], timeout=20, check=False)
    if not Path(oddil).exists():
        raise StrojChyba("Nový oddíl se neobjevil.")


def _vlastnik(cesta):
    import grp
    _skupina()
    gid = grp.getgrnam(SKUPINA).gr_gid
    os.chown(cesta, 0, gid)
    os.chmod(cesta, 0o2775)


def _obsazeni(cesta):
    if not Path(cesta).is_dir():
        return None
    stav = os.statvfs(cesta)
    celkem = stav.f_blocks * stav.f_frsize
    volno = stav.f_bavail * stav.f_frsize
    return {"celkem": _lidske(celkem), "obsazeno": _lidske(celkem - volno), "volno": _lidske(volno)}


def _volno(cesta):
    if not Path(cesta).is_dir():
        return ""
    stav = os.statvfs(cesta)
    return _lidske(stav.f_bavail * stav.f_frsize)


def _dopln_zrcadlo(seznam):
    import raid
    zrcadlo = raid.prehled_zrcadla()
    if zrcadlo:
        seznam.append(zrcadlo)


def disky():
    try:
        _sdileni.dopln_slozky_z_disku()
    except Exception:
        pass
    seznam = []
    datovy = None
    vic_disku = False
    try:
        datovy = _datovy()
    except StrojChyba as chyba:
        vic_disku = "víc disků" in str(chyba)
    for polozka in _blokova():
        if polozka.get("type") != "disk" or not _je_jmeno_disku(polozka.get("name")):
            continue
        systemovy = _je_system(polozka)
        je_datovy = datovy is not None and polozka.get("name") == datovy.get("name")
        if not systemovy and not je_datovy:
            continue
        oddily = [dite for dite in _potomci(polozka) if dite.get("type") == "part"]
        svazek = any((dite.get("label") or "") == "PISM" and (dite.get("mountpoint") or "") == str(MISTO) for dite in oddily)
        popis = {
            "nazev": "Systémový disk" if systemovy else "Datový disk",
            "model": (polozka.get("model") or "").strip() or "Neznámý disk",
            "velikost": _lidske(int(polozka.get("size") or 0)),
            "pripojeni": _popis_pripojeni(polozka.get("tran")),
            "systemovy": systemovy,
            "svazek": svazek,
            "volno": _volno("/") if systemovy else (_volno(MISTO) if svazek else ""),
        }
        if not systemovy and not svazek and oddily:
            popis["poznamka"] = "Ještě to není datový disk."
        if not systemovy:
            popis["klic"] = "hlavni"
            popis["lze_formatovat"] = len(oddily) == 1
        seznam.append(popis)
    for dalsi in _seznam_datovych():
        if dalsi["hlavni"]:
            continue
        seznam.append({
            "nazev": "Datový disk",
            "model": dalsi["model"],
            "velikost": dalsi["velikost"],
            "pripojeni": dalsi.get("pripojeni") or "",
            "systemovy": False,
            "svazek": True,
            "volno": dalsi["volno"],
            "klic": dalsi["klic"],
            "pripojeny_oddil": dalsi["pripojeny_oddil"],
            "lze_formatovat": dalsi["lze_formatovat"],
        })
    seznam.sort(key=lambda polozka: 0 if polozka.get("systemovy") else 1)
    _dopln_zrcadlo(seznam)
    ma_svazek = any(
        (polozka.get("svazek") and not polozka.get("systemovy")) or (polozka.get("zrcadlo") and polozka.get("svazek"))
        for polozka in seznam
    )
    return {
        "disky": seznam,
        "kandidati": _kandidati(),
        "lze_pridat": datovy is not None and not ma_svazek,
        "ma_svazek": ma_svazek,
        "vic_disku": vic_disku,
    }


def _je_v_poli(disk):
    for dite in _potomci(disk):
        if str(dite.get("type") or "").startswith("raid"):
            return True
        if (dite.get("fstype") or "") == "linux_raid_member":
            return True
    return False


def _kandidati():
    vysledek = []
    for disk in _blokova():
        if not _vhodny_kandidat(disk):
            continue
        jmeno = str(disk.get("name") or "")
        if _ma_svazek_pism(disk) or _je_dalsi(disk) or _je_v_poli(disk) or _ma_znacku(disk, "PISM"):
            continue
        try:
            bajty = int(disk.get("size") or 0)
        except (TypeError, ValueError):
            bajty = 0
        if bajty <= 0:
            continue
        vysledek.append({
            "jmeno": jmeno,
            "model": (disk.get("model") or "").replace("_", " ").strip() or "Neznámý disk",
            "velikost": _lidske(bajty),
            "pripojeni": _popis_pripojeni(disk.get("tran")),
        })
    return vysledek


def _ma_znacku(disk, znacka):
    return any((dite.get("label") or "") == znacka for dite in _potomci(disk))


def _je_dalsi(disk):
    for dite in _potomci(disk):
        if (dite.get("label") or "") == ZNACKA_DALSI:
            return True
        montaz = dite.get("mountpoint") or ""
        if montaz.startswith(str(DALSI_KOREN) + "/"):
            return True
    return False


def _pripojene_ve_fstab(radky):
    pripojene = {}
    for radek in radky:
        casti = radek.split()
        if (len(casti) >= 8 and casti[0].startswith("UUID=") and casti[2] == "ext4"
                and radek.endswith(ZNACKA_PRIPOJENEHO)):
            uuid = casti[0][5:].lower()
            if re.fullmatch(r"[0-9a-f-]{36}", uuid) and casti[1] == str(DALSI_KOREN / uuid):
                pripojene[uuid] = casti[1]
    return pripojene


def _radky_fstab():
    return FSTAB.read_text(encoding="utf-8").splitlines() if FSTAB.exists() else []


def _uloz_fstab_bez_preruseni(radky):
    fd, docasny = tempfile.mkstemp(prefix=".pism-fstab-", dir=FSTAB.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as soubor:
            soubor.write("\n".join(radky) + "\n")
        os.chmod(docasny, FSTAB.stat().st_mode & 0o777 if FSTAB.exists() else 0o644)
        os.replace(docasny, FSTAB)
    finally:
        Path(docasny).unlink(missing_ok=True)


def _cteni_zarizeni(jmeno):
    _beh(["dd", f"if={_cesta_disku(jmeno)}", "of=/dev/null", "bs=4096", "count=1", "status=none"], cas=5)


def _otisk_fs(jmeno):
    try:
        vysledek = subprocess.run(
            ["blkid", "-p", "-o", "export", str(_cesta_disku(jmeno))],
            capture_output=True, text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as chyba:
        raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.") from chyba
    if vysledek.returncode not in {0, 2} or vysledek.stderr.strip():
        raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.")
    udaje = dict(radek.split("=", 1) for radek in vysledek.stdout.splitlines() if "=" in radek)
    return udaje.get("TYPE", ""), udaje.get("UUID", "").lower()


def _totoznost_nabidky(disk):
    try:
        poradi = (Path("/sys/class/block") / disk["name"] / "diskseq").read_text(encoding="ascii").strip()
    except OSError:
        poradi = ""
    oddily = [list(str(dite.get(klic) or "") for klic in ("name", "type", "size", "fstype", "uuid"))
              for dite in _potomci(disk)]
    return [*list(_totoznost(disk)), poradi, sorted(oddily)]


def _pripoje_bloku(blok):
    pripoje = blok.get("mountpoints") or []
    if isinstance(pripoje, str):
        pripoje = pripoje.splitlines()
    return set(filter(None, [blok.get("mountpoint"), *pripoje]))


def _ma_slozky_pism(misto):
    koren = misto / "slozky"
    if koren.is_symlink() or (koren.exists() and not koren.is_dir()):
        raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.")
    if not koren.is_dir():
        return False
    with os.scandir(koren) as polozky:
        return any(p.name != "global" and JMENO_SLOZKY.fullmatch(p.name)
                   and p.is_dir(follow_symlinks=False) for p in polozky)


def _over_cteni_ext4(cesta):
    misto = Path(tempfile.mkdtemp(prefix="pism-disk-"))
    pripojeno = False
    try:
        _beh(["mount", "-t", "ext4", "-o", "ro,noload,nodev,nosuid,noexec", str(cesta), str(misto)], cas=5)
        pripojeno = True
        with os.scandir(misto) as zaznamy:
            next(zaznamy, None)
        return _ma_slozky_pism(misto)
    finally:
        if pripojeno or misto.is_mount():
            _beh(["umount", str(misto)], cas=5)
        misto.rmdir()


def _nabidka_disku(disk, zarizeni, pripojene):
    if not _vhodny_kandidat(disk) or _je_v_poli(disk):
        return None
    oddily_disku = [dite for dite in disk.get("children") or [] if dite.get("type") == "part"]
    oddily = oddily_disku or [disk]
    spravovany = _ma_svazek_pism(disk) or _je_dalsi(disk)
    for dite in _potomci(disk):
        pripoje = _pripoje_bloku(dite)
        if pripoje and not (pripojene.get(str(dite.get("uuid") or "").lower()) in pripoje
                            or (dite.get("label") == "PISM" and str(MISTO) in pripoje)
                            or (dite.get("label") == ZNACKA_DALSI
                                and any(misto.startswith(str(DALSI_KOREN) + "/") for misto in pripoje))):
            return None
        spravovany = spravovany or bool(pripoje)
    uuidy = [str(dite.get("uuid") or "").lower() for blok in zarizeni for dite in _potomci(blok)
             if dite.get("type") in {"disk", "part"}]
    nabidka = {"jmeno": disk["name"], "model": (disk.get("model") or "").strip() or "Neznámý disk",
               "velikost": _lidske(int(disk["size"])), "pripojeni": _popis_pripojeni(disk.get("tran")),
               "totoznost": _totoznost_nabidky(disk), "oddily": [], "format": False}
    try:
        _cteni_zarizeni(disk["name"])
        if oddily != [disk]:
            typ_disku, _ = _otisk_fs(disk["name"])
            if typ_disku:
                raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.")
        for oddil in oddily:
            if oddil is not disk:
                _cteni_zarizeni(oddil["name"])
            typ, uuid = _otisk_fs(oddil["name"])
            if (typ in CIZI_VRSTVA or typ in {"linux_raid_member", "swap"}
                    or (oddil.get("fstype") and oddil["fstype"] != typ)):
                raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.")
            if typ != "ext4" or _pripoje_bloku(oddil):
                continue
            evidovany_uuid = str(oddil.get("uuid") or "").lower()
            if (not re.fullmatch(r"[0-9a-f-]{36}", uuid) or (evidovany_uuid and evidovany_uuid != uuid)
                    or uuidy.count(uuid) > int(evidovany_uuid == uuid)
                    or (uuid in pripojene and Path(pripojene[uuid]).is_mount())):
                raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.")
            ma_slozky = _over_cteni_ext4(_cesta_disku(oddil["name"]))
            if len(oddily_disku) != 1 or not ma_slozky:
                continue
            nabidka["oddily"].append({"jmeno": oddil["name"], "uuid": uuid,
                                      "velikost": _lidske(int(oddil["size"])),
                                      "nazev": str(oddil.get("label") or "")})
        if len({oddil["uuid"] for oddil in nabidka["oddily"]}) != len(nabidka["oddily"]):
            raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.")
    except (OSError, StrojChyba, ValueError):
        nabidka["oddily"] = []
        nabidka["hlaseni"] = "Disk nebo některý jeho oddíl nelze bezpečně přečíst. PISM ho nebude formátovat."
    else:
        nabidka["format"] = not spravovany and not nabidka["oddily"]
        if len(oddily_disku) > 1:
            nabidka["hlaseni"] = "Disk obsahuje více oddílů. PISM ho nemůže připojit bez přípravy. Pro provoz v PISM musí mít jeden oddíl ext4."
    return nabidka if nabidka["oddily"] or nabidka["format"] or nabidka.get("hlaseni") else None


def disky_k_pridani():
    zarizeni = _blokova()
    pripojene = _pripojene_ve_fstab(_radky_fstab())
    return {"kandidati": [nabidka for disk in zarizeni
                          if (nabidka := _nabidka_disku(disk, zarizeni, pripojene))]}


def _over_nabidku_disku(jmeno, totoznost):
    zarizeni = _blokova()
    disk = next((polozka for polozka in zarizeni if polozka.get("name") == jmeno), None)
    if not disk or not _vhodny_kandidat(disk) or _totoznost_nabidky(disk) != totoznost:
        raise StrojChyba("Disk se mezitím změnil. Nic se nesmazalo.")
    nabidka = _nabidka_disku(disk, zarizeni, _pripojene_ve_fstab(_radky_fstab()))
    if not nabidka or not (nabidka["oddily"] or nabidka["format"]):
        raise StrojChyba("Disk už není v nabídce. Otevři Přidat disk znovu.")
    return disk, nabidka


def pripoj_datovy_oddil(jmeno, totoznost, oddil, uuid):
    disk, nabidka = _over_nabidku_disku(jmeno, totoznost)
    if not any(volba["jmeno"] == oddil and volba["uuid"] == uuid for volba in nabidka["oddily"]):
        raise StrojChyba("Oddíl se mezitím změnil nebo už není v nabídce.")
    soucasny = _znovu_ten_disk(disk)
    if (_totoznost_nabidky(soucasny) != totoznost or _ma_chraneny_pripoj(soucasny) or _je_v_poli(soucasny)
            or sum(p.get("type") == "part" for p in _potomci(soucasny)) != 1
            or not any(p.get("name") == oddil and not _pripoje_bloku(p) for p in _potomci(soucasny))
            or _otisk_fs(oddil) != ("ext4", uuid)):
        raise StrojChyba("Oddíl se mezitím změnil nebo už není v nabídce.")
    misto = DALSI_KOREN / uuid
    misto.mkdir(parents=True, exist_ok=True)
    if misto.is_symlink() or misto.is_mount() or any(misto.iterdir()):
        raise StrojChyba("Místo pro připojení oddílu už je obsazené.")
    volby = "defaults,nofail,noatime,nodev,nosuid,noexec"
    radky = _radky_fstab()
    radky = [radek for radek in radky if not (radek.startswith(f"UUID={uuid} ")
                                             and radek.endswith(ZNACKA_PRIPOJENEHO))]
    if any(len(casti := radek.split()) >= 2 and not radek.lstrip().startswith("#")
           and (casti[0].lower() == f"uuid={uuid}" or casti[1] == str(misto)) for radek in radky):
        raise StrojChyba("Místo pro připojení oddílu už je obsazené.")
    pripojeno = False
    try:
        _beh(["mount", "-t", "ext4", "-o", volby, str(_cesta_disku(oddil)), str(misto)], cas=15)
        pripojeno = True
        if not _ma_slozky_pism(misto):
            raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.")
        radky.append(f"UUID={uuid} {misto} ext4 {volby} 0 2 {ZNACKA_PRIPOJENEHO}")
        _uloz_fstab_bez_preruseni(radky)
    except (OSError, StrojChyba) as chyba:
        if pripojeno or misto.is_mount():
            _beh(["umount", str(misto)], cas=10)
        raise StrojChyba("Disk nebo některý jeho oddíl nelze bezpečně připojit.") from chyba
    try:
        _obnov_ftp()
    except StrojChyba:
        pass
    return disky()


def _seznam_datovych():
    vysledek = []
    pripojene = _pripojene_ve_fstab(_radky_fstab())
    for disk in _blokova():
        if disk.get("type") != "disk":
            continue
        model = (disk.get("model") or "").replace("_", " ").strip() or "Neznámý disk"
        try:
            velikost = _lidske(int(disk.get("size") or 0))
        except (TypeError, ValueError):
            velikost = ""
        jmeno = str(disk.get("name") or "")
        for dite in _potomci(disk):
            if dite.get("type") not in {"part", "disk"}:
                continue
            label = dite.get("label") or ""
            montaz = dite.get("mountpoint") or ""
            uuid = str(dite.get("uuid") or "").lower()
            pripoje = _pripoje_bloku(dite)
            if not uuid:
                uuid = next((znacka for znacka, misto in pripojene.items() if misto in pripoje), "")
            if pripojene.get(uuid) in pripoje:
                montaz = pripojene[uuid]
            if label == "PISM" and montaz == str(MISTO):
                vysledek.append({
                    "klic": "hlavni",
                    "hlavni": True,
                    "model": model,
                    "velikost": velikost,
                    "volno": _volno(MISTO),
                    "misto": str(MISTO),
                    "jmeno": jmeno,
                    "uuid": uuid,
                    "pripojeni": _popis_pripojeni(disk.get("tran")),
                })
            elif uuid and (montaz == pripojene.get(uuid)
                           or (label == ZNACKA_DALSI and montaz.startswith(str(DALSI_KOREN) + "/"))):
                vysledek.append({
                    "klic": uuid,
                    "hlavni": False,
                    "model": model,
                    "velikost": velikost,
                    "volno": _volno(montaz),
                    "misto": montaz,
                    "jmeno": jmeno,
                    "uuid": uuid,
                    "pripojeni": _popis_pripojeni(disk.get("tran")),
                    "pripojeny_oddil": dite.get("name") if montaz == pripojene.get(uuid) else "",
                    "lze_formatovat": montaz != pripojene.get(uuid)
                    and sum(p.get("type") == "part" for p in _potomci(disk)) == 1,
                })
    return vysledek


def mista_pro_slozky():
    mista = []
    for disk in _seznam_datovych():
        if Path(disk["misto"]).is_mount():
            mista.append({
                "klic": disk["klic"],
                "model": disk["model"],
                "velikost": disk["velikost"],
                "pripojeni": disk.get("pripojeni") or "",
                "misto": disk["misto"],
                "cleny": [],
            })
    import raid
    zrcadlo = raid.prehled_zrcadla()
    if zrcadlo and zrcadlo.get("pripojeno"):
        mista.append({
            "klic": "zrcadlo",
            "model": "Zrcadlo",
            "velikost": zrcadlo.get("velikost") or "",
            "misto": str(raid.RAID_MISTO),
            "cleny": zrcadlo.get("cleny") or [],
        })
    return mista


def _blok_podle_jmena(jmeno):
    jmeno = str(jmeno or "")
    if not _je_jmeno_disku(jmeno):
        raise StrojChyba("Disk nejde poznat.")
    for disk in _blokova():
        if disk.get("type") == "disk" and disk.get("name") == jmeno:
            return disk
    raise StrojChyba("Disk už není připojený.")


def disk_ma_sdileni(disk):
    return _ma_svazek_pism(disk) or _je_dalsi(disk)


def _klic_podle_jmena(jmeno):
    for disk in _seznam_datovych():
        if disk["jmeno"] == jmeno:
            return disk["klic"]
    return ""


def _smart_raw(data, cislo):
    for radek in (data.get("ata_smart_attributes") or {}).get("table") or []:
        if radek.get("id") != cislo:
            continue
        try:
            return int((radek.get("raw") or {}).get("value") or 0)
        except (TypeError, ValueError):
            return 0
    return 0


def _smart_json(zarizeni):
    if not shutil.which("smartctl"):
        return None
    for prikaz in (
        ["smartctl", "-j", "-a", zarizeni],
        ["smartctl", "-j", "-d", "sat", "-a", zarizeni],
        ["smartctl", "-j", "-d", "nvme", "-a", zarizeni],
    ):
        try:
            vysledek = subprocess.run(prikaz, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            continue
        try:
            data = json.loads(vysledek.stdout or "{}")
        except json.JSONDecodeError:
            continue
        stav = data.get("smart_status")
        if isinstance(stav, dict) and "passed" in stav:
            return data
    return None


def _disk_pro_smart(klic):
    klic = str(klic or "")
    if klic.startswith("raid:"):
        jmeno = klic.split(":", 1)[1]
        if not _je_jmeno_disku(jmeno):
            return {"lze": False, "veta": "Není disk k dispozici."}
        import raid
        zrcadlo = raid.prehled_zrcadla() or {}
        cleny = zrcadlo.get("cleny_disky") or []
        if not any(clen.get("jmeno") == jmeno for clen in cleny):
            return {"lze": False, "veta": "Není disk k dispozici."}
        try:
            return _blok_podle_jmena(jmeno)
        except StrojChyba:
            return {"lze": False, "veta": "Není disk k dispozici."}
    if klic:
        nalezeny = next((polozka for polozka in _seznam_datovych() if polozka["klic"] == klic), None)
        if not nalezeny:
            return {"lze": False, "veta": "Není disk k dispozici."}
        try:
            return _blok_podle_jmena(nalezeny["jmeno"])
        except StrojChyba:
            return {"lze": False, "veta": "Není disk k dispozici."}
    try:
        return _datovy()
    except StrojChyba:
        return {"lze": False, "veta": "Není disk k dispozici."}


def _kratky_smart(klic):
    stav = smart(klic)
    if stav.get("lze") and stav.get("stav_text"):
        return stav["stav_text"]
    return "nejde přečíst"


def smart(klic=""):
    disk = _disk_pro_smart(klic)
    if disk.get("lze") is False:
        return disk
    jmeno = str(disk.get("name", ""))
    if _je_system(disk):
        return {"lze": False, "veta": "Systémový disk SMART nemá."}
    data = _smart_json(str(_cesta_disku(jmeno)))
    if not data:
        return {"lze": False, "veta": "Z tohoto disku SMART nejde přečíst."}
    proslo = bool((data.get("smart_status") or {}).get("passed"))
    model = (data.get("model_name") or disk.get("model") or "").replace("_", " ").strip() or "Neznámý disk"
    teplota = (data.get("temperature") or {}).get("current")
    hodiny = (data.get("power_on_time") or {}).get("hours")
    if not isinstance(hodiny, int):
        hodiny = _smart_raw(data, 9)
    presunuta = _smart_raw(data, 5)
    cekajici = _smart_raw(data, 197)
    neopravitelna = _smart_raw(data, 198)
    spatne = []
    if not proslo:
        spatne.append("kontrola neprošla")
    if cekajici > 0:
        spatne.append("čekající poškozená místa")
    if neopravitelna > 0:
        spatne.append("neopravitelná místa")
    if presunuta >= 100:
        spatne.append("hodně přesunutých míst")
    if isinstance(teplota, (int, float)) and not isinstance(teplota, bool) and teplota >= 60:
        spatne.append("disk je příliš horký")
    dobre = []
    if 0 < presunuta < 100:
        dobre.append("má přesunutá poškozená místa")
    if isinstance(teplota, (int, float)) and not isinstance(teplota, bool) and 50 <= teplota < 60:
        dobre.append("je teplý")
    if isinstance(hodiny, int) and hodiny >= 40000:
        dobre.append("je už dlouho v provozu")
    if spatne:
        stav, text, veta = "spatny", "Špatný", "Disk hlásí problém. Data na něm jsou v ohrožení."
    elif dobre:
        stav, text, veta = "dobry", "Dobrý", "Disk běží, ale " + dobre[0] + "."
    else:
        stav, text, veta = "vyborny", "Výborný", "Disk je v pořádku a nic nehlásí."
    mista = []
    if presunuta:
        mista.append(f"přesunutá místa: {presunuta}")
    if cekajici:
        mista.append(f"čekající místa: {cekajici}")
    if neopravitelna:
        mista.append(f"neopravitelná místa: {neopravitelna}")
    beh = "nejde zjistit"
    if isinstance(hodiny, int) and hodiny >= 0:
        beh = f"{hodiny:,}".replace(",", " ") + " hodin"
    teplota_text = "nejde zjistit"
    if isinstance(teplota, (int, float)) and not isinstance(teplota, bool):
        teplota_text = f"{int(teplota)} °C"
    return {
        "lze": True,
        "stav": stav,
        "stav_text": text,
        "veta": veta,
        "model": model,
        "teplota": teplota_text,
        "beh": beh,
        "mista": ", ".join(mista) if mista else "žádná",
    }


def _fstab(uuid):
    radek = f"UUID={uuid} {MISTO} ext4 defaults,noatime 0 2 # pism-svazek"
    radky = []
    if FSTAB.exists():
        radky = [
            line for line in FSTAB.read_text(encoding="utf-8").splitlines()
            if "pism-svazek" not in line and "# pism-ftp" not in line
        ]
    radky.append(radek)
    FSTAB.write_text("\n".join(radky) + "\n", encoding="utf-8")


def _priprav_prazdny(disk, label):
    jmeno = str(disk.get("name") or "")
    disk = _znovu_ten_disk(disk)
    jmeno = str(disk.get("name") or "")
    _odpoj_ftp()
    for dite in _potomci(disk):
        if dite is disk:
            continue
        _odpoj(dite.get("mountpoint"))
    cesta = str(_cesta_disku(jmeno))
    _beh(["wipefs", "-a", cesta], cas=120)
    _beh(["sfdisk", "--wipe", "always", "--wipe-partitions", "always", cesta], vstup="label: gpt\n,\n", cas=120)
    oddil = _oddil(disk)
    _pockej_na_oddil(cesta, oddil)
    _beh(["mkfs.ext4", "-F", "-L", label, oddil], cas=180)
    uuid = _beh(["blkid", "-s", "UUID", "-o", "value", oddil]).stdout.strip().lower()
    if not re.fullmatch(r"[0-9a-f-]{8,}", uuid):
        raise StrojChyba("Nový svazek nemá značku.")
    return oddil, uuid


def _token_uuid(uuid):
    token = re.sub(r"[^0-9a-f]", "", str(uuid or "").lower())[:8]
    if not re.fullmatch(r"[0-9a-f]{8}", token):
        raise StrojChyba("Nový svazek nemá značku.")
    return token


def _zaloz_hlavni(disk):
    oddil, uuid = _priprav_prazdny(disk, "PISM")
    MISTO.mkdir(parents=True, exist_ok=True)
    _beh(["mount", oddil, str(MISTO)])
    _fstab(uuid)
    _skupina()
    SLOZKY_DIR.mkdir(parents=True, exist_ok=True)
    _vlastnik(SLOZKY_DIR)


def _pridej_dalsi_fstab(uuid, misto):
    radek = f"UUID={uuid} {misto} ext4 defaults,noatime 0 2 # pism-dalsi"
    radky = []
    if FSTAB.exists():
        radky = [
            line for line in FSTAB.read_text(encoding="utf-8").splitlines()
            if f"UUID={uuid} " not in line or "# pism-dalsi" not in line
        ]
    radky.append(radek)
    FSTAB.write_text("\n".join(radky) + "\n", encoding="utf-8")


def _odeber_mista_z_fstab(mista):
    cile = {str(misto) for misto in mista}
    if not FSTAB.exists():
        return
    nove = []
    for line in FSTAB.read_text(encoding="utf-8").splitlines():
        casti = line.split()
        if len(casti) >= 2 and casti[1] in cile and ("pism-svazek" in line or "pism-dalsi" in line):
            continue
        nove.append(line)
    FSTAB.write_text(("\n".join(nove).rstrip() + "\n") if nove else "", encoding="utf-8")


def _zaloz_dalsi(disk):
    oddil, uuid = _priprav_prazdny(disk, ZNACKA_DALSI)
    misto = DALSI_KOREN / _token_uuid(uuid)
    misto.mkdir(parents=True, exist_ok=True)
    _beh(["mount", oddil, str(misto)])
    _pridej_dalsi_fstab(uuid, misto)
    koren = misto / "slozky"
    koren.mkdir(parents=True, exist_ok=True)
    _vlastnik(koren)


def vytvor_svazek(jmeno, totoznost):
    blok, nabidka = _over_nabidku_disku(jmeno, totoznost)
    if not nabidka["format"]:
        raise StrojChyba("Disk se nesmí formátovat. Otevři Přidat disk znovu.")
    blok = _znovu_ten_disk(blok)
    if (_totoznost_nabidky(blok) != totoznost or _ma_chraneny_pripoj(blok) or _je_v_poli(blok)
            or any(_pripoje_bloku(p) for p in _potomci(blok))):
        raise StrojChyba("Disk se mezitím změnil. Nic se nesmazalo.")
    if MISTO.is_mount() or _seznam_datovych() or any("# pism-svazek" in radek for radek in _radky_fstab()):
        _zaloz_dalsi(blok)
    else:
        _zaloz_hlavni(blok)
    return disky()


def _odeber_svazek_z_fstab():
    if not FSTAB.exists():
        return
    radky = [
        line for line in FSTAB.read_text(encoding="utf-8").splitlines()
        if "pism-svazek" not in line
    ]
    FSTAB.write_text(("\n".join(radky).rstrip() + "\n") if radky else "", encoding="utf-8")


def _nacti_mimo():
    if not SOUBOR_MIMO.is_file():
        return []
    try:
        data = json.loads(SOUBOR_MIMO.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    zrcadla = data.get("zrcadla") if isinstance(data, dict) else None
    if not isinstance(zrcadla, list):
        return []
    return [str(polozka) for polozka in zrcadla if str(polozka)]


def _uloz_mimo(zrcadla):
    DATA.mkdir(parents=True, exist_ok=True)
    SOUBOR_MIMO.write_text(
        json.dumps({"zrcadla": zrcadla}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def mimo_zrcadla():
    return _nacti_mimo()


def pridej_mimo_zrcadlo(znacka):
    znacka = str(znacka or "")
    if not znacka:
        return
    zrcadla = _nacti_mimo()
    if znacka not in zrcadla:
        zrcadla.append(znacka)
        _uloz_mimo(zrcadla)


def odeber_mimo_zrcadlo(znacka):
    znacka = str(znacka or "")
    zrcadla = [polozka for polozka in _nacti_mimo() if polozka != znacka]
    _uloz_mimo(zrcadla)


def _vrat_slozky(puvod):
    _uloz_slozky(puvod)
    try:
        _samba()
    except StrojChyba:
        pass


def _uvolni_slozky(klice, mista, hlaseni):
    puvod = _nacti_slozky()
    nech = {nazev: zaznam for nazev, zaznam in puvod.items() if _klic_slozky(zaznam) not in klice}
    _uloz_slozky(nech)
    try:
        _samba()
        _odpoj_ftp()
        for misto in mista:
            if misto and Path(misto).is_mount():
                _beh(["umount", str(misto)])
    except StrojChyba as chyba:
        _vrat_slozky(puvod)
        if "FTP" in str(chyba):
            raise
        raise StrojChyba(hlaseni) from chyba


def _vycisti_disk(blok, jmeno):
    blok = _znovu_ten_disk(blok)
    jmeno = str(blok.get("name") or jmeno)
    for dite in _potomci(blok):
        if dite.get("type") != "part":
            continue
        cesta_oddilu = _cesta_disku(dite.get("name"))
        if cesta_oddilu.exists():
            _beh(["wipefs", "-a", str(cesta_oddilu)], cas=120)
    _beh(["wipefs", "-a", str(_cesta_disku(jmeno))], cas=120)


def _datovy_klic(klic):
    klic = str(klic or "hlavni")
    cil = next((disk for disk in _seznam_datovych() if disk["klic"] == klic), None)
    if not cil:
        raise StrojChyba("Disk není.")
    blok = _znovu_ten_disk(_blok_podle_jmena(cil["jmeno"]))
    return cil, blok


def formatuj_disk(klic="hlavni"):
    cil, blok = _datovy_klic(klic)
    _over_format_datoveho(cil, blok)
    _uvolni_slozky({cil["klic"]}, [cil["misto"]], "Disk se nepodařilo naformátovat.")
    try:
        if cil["hlavni"]:
            _zaloz_hlavni(blok)
        else:
            _zaloz_dalsi(blok)
            _odeber_mista_z_fstab([cil["misto"]])
    except StrojChyba as chyba:
        raise StrojChyba("Disk se nepodařilo naformátovat.") from chyba
    try:
        _samba()
    except StrojChyba:
        pass
    return disky()


def odeber_disk(klic="hlavni", smazat=False):
    cil, blok = _datovy_klic(klic)
    if smazat:
        _over_format_datoveho(cil, blok)
    _uvolni_slozky({cil["klic"]}, [cil["misto"]], "Disk se nepodařilo odebrat.")
    _odeber_mista_z_fstab([cil["misto"]])
    if smazat:
        try:
            _vycisti_disk(blok, cil["jmeno"])
        except StrojChyba as chyba:
            raise StrojChyba("Disk se nepodařilo smazat.") from chyba
    try:
        _obnov_ftp()
    except StrojChyba:
        pass
    return disky()


def _over_format_datoveho(cil, blok):
    if (cil.get("pripojeny_oddil") or _ma_chraneny_pripoj(blok) or _je_v_poli(blok)
            or sum(dite.get("type") == "part" for dite in _potomci(blok)) > 1):
        raise StrojChyba("Disk se nesmí formátovat. Nejdřív oddíly odeber bez smazání.")


def smaz_disk(klic="hlavni"):
    return odeber_disk(klic, True)


def over_heslo(heslo, nove=True):
    heslo = str(heslo or "")
    if any(znak in heslo for znak in ("\n", "\r", "\0")):
        raise StrojChyba("Heslo nesmí obsahovat konec řádku.")
    if nove and len(heslo) < 8:
        raise StrojChyba("Heslo má mít aspoň 8 znaků.")
    if not heslo:
        raise StrojChyba("Heslo má mít aspoň 8 znaků.")
    return heslo


def _linux_uid(ucet):
    beh = subprocess.run(["id", "-u", ucet], capture_output=True, text=True)
    if beh.returncode != 0:
        return None
    try:
        return int((beh.stdout or "").strip())
    except ValueError:
        return None


def _linux_shell(ucet):
    beh = subprocess.run(["getent", "passwd", ucet], capture_output=True, text=True)
    if beh.returncode != 0:
        return ""
    casti = (beh.stdout or "").strip().split(":")
    return casti[-1] if casti else ""


def _cizi_linux_ucet(ucet):
    uid = _linux_uid(ucet)
    if uid is None:
        return False
    if uid < 1000:
        return True
    return _linux_shell(ucet) not in {
        "/usr/sbin/nologin",
        "/sbin/nologin",
        "/bin/false",
        "/usr/bin/false",
    }


def _ucet_je_v_pism(ucet):
    soubor = DATA / "uzivatele.json"
    if not soubor.is_file():
        return False
    try:
        data = json.loads(soubor.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return isinstance(data.get(ucet), dict)


def zajisti_ucet(ucet, heslo, nove=False):
    if ucet in ZAKAZANE or not JMENO_UCTU.fullmatch(ucet):
        raise StrojChyba("Takový účet nejde založit.")
    heslo = over_heslo(heslo, nove)
    if _linux_uid(ucet) is not None and _linux_uid(ucet) < 1000:
        raise StrojChyba("Takový účet nejde založit.")
    _skupina()
    existuje = _linux_uid(ucet) is not None
    if nove and existuje and _cizi_linux_ucet(ucet):
        raise StrojChyba("Takový účet už v systému je.")
    if not nove and existuje and not _ucet_je_v_pism(ucet) and _cizi_linux_ucet(ucet):
        raise StrojChyba("Takový účet už v systému je.")
    if not existuje:
        _beh(["useradd", "-M", "-s", "/usr/sbin/nologin", "-G", SKUPINA, ucet])
    else:
        if _cizi_linux_ucet(ucet):
            raise StrojChyba("Takový účet už v systému je.")
        _beh(["usermod", "-a", "-G", SKUPINA, ucet])
    _beh(["chpasswd"], vstup=f"{ucet}:{heslo}\n")
    _beh(["smbpasswd", "-a", "-s", ucet], vstup=f"{heslo}\n{heslo}\n")
    _beh(["smbpasswd", "-e", ucet])
    if _ucet_v_pism_vypnuty(ucet):
        nastav_aktivni(ucet, False)
        return
    _obnov_ftp()


def _ucet_v_pism_vypnuty(ucet):
    soubor = DATA / "uzivatele.json"
    if not soubor.is_file():
        return False
    try:
        data = json.loads(soubor.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    zaznam = data.get(ucet)
    return isinstance(zaznam, dict) and zaznam.get("aktivni") is False


def nastav_aktivni(ucet, aktivni):
    if subprocess.run(["id", ucet], capture_output=True).returncode != 0:
        return
    if aktivni:
        _beh(["usermod", "-U", ucet])
        _beh(["smbpasswd", "-e", ucet])
    else:
        _beh(["usermod", "-L", ucet])
        _beh(["smbpasswd", "-d", ucet])
    _obnov_ftp()
    try:
        _samba()
    except StrojChyba:
        pass


def smaz_ucet(ucet):
    ucet = str(ucet or "").strip().lower()
    if ucet in ZAKAZANE or not JMENO_UCTU.fullmatch(ucet):
        raise StrojChyba("Tento účet nejde odebrat.")
    data = _nacti_slozky()
    meneno = False
    for zaznam in data.values():
        prava = zaznam.setdefault("prava", {})
        if ucet in prava:
            prava.pop(ucet, None)
            meneno = True
    if meneno:
        _uloz_slozky(data)
    subprocess.run(["smbpasswd", "-x", ucet], capture_output=True)
    if _linux_uid(ucet) is not None and not _cizi_linux_ucet(ucet):
        try:
            _beh(["userdel", ucet])
        except StrojChyba as chyba:
            raise StrojChyba("Účet se nepodařilo odebrat.") from chyba
    if meneno:
        _samba()
    else:
        _obnov_ftp()


def _jednotka_bezi(jednotka):
    return subprocess.run(["systemctl", "is-active", "--quiet", jednotka]).returncode == 0


def _jednotka_zapnuta(jednotka):
    return subprocess.run(["systemctl", "is-enabled", "--quiet", jednotka]).returncode == 0


def _stav_sluzby(zapnuto, bezi):
    if bezi:
        return "běží"
    if zapnuto:
        return "zapnutá, ale neběží"
    return "vypnutá"


def _aktivni_ucty():
    soubor = DATA / "uzivatele.json"
    if not soubor.is_file():
        return []
    try:
        data = json.loads(soubor.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    ucty = []
    for jmeno, zaznam in data.items():
        if not isinstance(zaznam, dict) or not zaznam.get("aktivni", True):
            continue
        if jmeno in ZAKAZANE or not JMENO_UCTU.fullmatch(jmeno):
            continue
        if subprocess.run(["id", jmeno], capture_output=True).returncode != 0:
            continue
        ucty.append(jmeno)
    return ucty


def _balicek(jmeno):
    if subprocess.run(["dpkg", "-s", jmeno], capture_output=True).returncode == 0:
        return
    tiche = {"DEBIAN_FRONTEND": "noninteractive"}
    _beh(["apt-get", "update"], cas=180, prostredi=tiche)
    _beh(["apt-get", "install", "-y", jmeno], cas=300, prostredi=tiche)



def _prepni_jednotku(jednotka, zapnuto, hlaseni):
    try:
        if zapnuto:
            _beh(["systemctl", "enable", "--now", jednotka])
        else:
            _beh(["systemctl", "disable", "--now", jednotka])
    except StrojChyba as chyba:
        raise StrojChyba(hlaseni) from chyba
    if zapnuto and not _jednotka_bezi(jednotka):
        raise StrojChyba(hlaseni)


def sluzby():
    ssh_zap = _jednotka_zapnuta("ssh")
    samba_zap = _jednotka_zapnuta("smbd")
    ftp_zap = _jednotka_zapnuta("vsftpd")
    return {"polozky": [
        {
            "id": "ssh",
            "nazev": "SSH",
            "port": 22,
            "zapnuto": ssh_zap,
            "stav": _stav_sluzby(ssh_zap, _jednotka_bezi("ssh")),
            "poznamka": "Když SSH vypneš, z jiného počítače se do zařízení nepřihlásíš, dokud ho zase nezapneš přímo u zařízení.",
        },
        {
            "id": "samba",
            "nazev": "Samba",
            "port": 445,
            "zapnuto": samba_zap,
            "stav": _stav_sluzby(samba_zap, _jednotka_bezi("smbd")),
            "poznamka": "Přihlášení stejnými účty jako do PISM. Vidíš jen sdílené složky, ke kterým máš právo. Když Sambu vypneš, složky v síti nebudou. FTPS může běžet dál.",
        },
        {
            "id": "ftp",
            "nazev": "FTPS",
            "port": 21,
            "zapnuto": ftp_zap,
            "stav": _stav_sluzby(ftp_zap, _jednotka_bezi("vsftpd")),
            "poznamka": "Přihlášení stejnými účty jako do PISM. FTPS je šifrované FTP. Vidíš jen sdílené složky, ke kterým máš právo. Bez hesla se nikdo nedostane.",
        },
    ]}


def obnov_ftp_po_certifikatu():
    soubor = Path("/etc/vsftpd.conf")
    try:
        text = soubor.read_text(encoding="utf-8")
    except OSError:
        return {}
    if "# pism" not in text:
        return {}
    try:
        _priprav_ftp(vyzaduje_disk=False)
    except StrojChyba:
        return {}
    if _jednotka_zapnuta("vsftpd") and not _jednotka_bezi("vsftpd"):
        try:
            _beh(["systemctl", "restart", "vsftpd"])
        except StrojChyba:
            pass
    return {}


def nastav_sluzbu(kod, zapnuto):
    kod = str(kod or "").strip()
    if not isinstance(zapnuto, bool):
        raise StrojChyba("Vyber zapnout, nebo vypnout.")
    if kod == "ssh":
        zajisti_ssh_zakaz()
        _prepni_jednotku("ssh", zapnuto, "SSH se nepodařilo přepnout.")
    elif kod == "samba":
        _prepni_jednotku("smbd", zapnuto, "Sambu se nepodařilo přepnout.")
        if zapnuto:
            subprocess.run(["systemctl", "enable", "--now", "nmbd"], capture_output=True)
            _samba()
        else:
            subprocess.run(["systemctl", "disable", "--now", "nmbd"], capture_output=True)
    elif kod == "ftp":
        if zapnuto:
            _priprav_ftp()
        _prepni_jednotku("vsftpd", zapnuto, "FTPS se nepodařilo přepnout.")
    else:
        raise StrojChyba("Taková služba není.")
    return sluzby()


def _text_release(klic):
    try:
        radky = Path("/etc/os-release").read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for radek in radky:
        if radek.startswith(klic + "="):
            return radek.split("=", 1)[1].strip().strip('"')
    return ""


def _jadro():
    try:
        druh = Path("/proc/sys/kernel/ostype").read_text(encoding="ascii").strip()
        verze = Path("/proc/sys/kernel/osrelease").read_text(encoding="ascii").strip()
    except OSError:
        return ""
    return f"{druh} {verze}".strip()


def _text_vetraku():
    if not je_podporovany_vetrak():
        return "Na tomto zařízení není dostupné."
    nastaveni = _nacti_vetrak()
    teplota, procent = _stav_behu_vetraku()
    if nastaveni["rezim"] == "rucne":
        text = f"Ručně {nastaveni['procent']} % na pinu {nastaveni['pin']}."
    else:
        text = f"Podle křivky na pinu {nastaveni['pin']}."
    if teplota:
        text += f" Teď {procent} %, {teplota} °C."
    return text


def system():
    try:
        with open("/proc/uptime", encoding="ascii") as handle:
            sekundy = int(float(handle.read().split()[0]))
    except (OSError, ValueError):
        sekundy = 0
    hodiny, zbytek = divmod(sekundy, 3600)
    minuty = zbytek // 60
    info = {}
    try:
        with open("/proc/meminfo", encoding="ascii") as handle:
            for radek in handle:
                klic, hodnota = radek.split(":", 1)
                info[klic] = int(hodnota.strip().split()[0]) * 1024
    except (OSError, ValueError):
        info = {}
    model = _model_stroje() or "neznámé zařízení"
    teplota = _teplota_cpu() or "nejde zjistit"
    try:
        cas = _beh(["date", "+%d.%m.%Y %H:%M"]).stdout.strip()
    except StrojChyba:
        cas = ""
    return {
        "jmeno": Path("/etc/hostname").read_text(encoding="utf-8").strip() if Path("/etc/hostname").is_file() else "",
        "verze": VERZE,
        "model": model,
        "cas": cas,
        "beh": f"{hodiny} h {minuty} min",
        "teplota": teplota,
        "pamet": _obsazeni_pomer(info.get("MemTotal", 0) - info.get("MemAvailable", 0), info.get("MemTotal", 0)),
        "system": _text_release("PRETTY_NAME"),
        "jadro": _jadro(),
        "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "vetrak": _text_vetraku(),
    }


def _napajeni(prikaz):
    if prikaz not in {"reboot", "poweroff"}:
        raise StrojChyba("Tohle nejde.")
    _beh(["systemd-run", "--on-active=2s", "--collect", "systemctl", prikaz], cas=20)


_rychlost_zamek = threading.Lock()
_rychlost_minule = {"zarizeni": "", "cas": 0.0, "prijem": 0, "odeslani": 0}


def _text_rychlosti(bajty):
    if bajty < 4 * 1024:
        return "0"
    if bajty < 1024 * 1024:
        return f"{max(1, int(bajty / 1024))} KB/s"
    return f"{bajty / (1024 * 1024):.1f} MB/s"


def _rozhrani_je_zive(zarizeni, soubor, hodnota):
    if not zarizeni or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", zarizeni):
        return False
    try:
        return Path(f"/sys/class/net/{zarizeni}/{soubor}").read_text(encoding="ascii").strip() == hodnota
    except OSError:
        return False


def _zarizeni_prenosa():
    import sit as sit_modul
    lan = sit_modul.lan_rozhrani()
    wifi = sit_modul.wifi_rozhrani()
    if _rozhrani_je_zive(lan, "carrier", "1"):
        return lan
    if _rozhrani_je_zive(wifi, "operstate", "up"):
        return wifi
    return ""


def rychlost_site():
    zarizeni = _zarizeni_prenosa()
    if not _rozhrani_je_zive(zarizeni, "carrier", "1") and not _rozhrani_je_zive(zarizeni, "operstate", "up"):
        return {"cteni": "0", "zapis": "0", "teplota": _teplota_cpu()}
    try:
        prijem = int(Path(f"/sys/class/net/{zarizeni}/statistics/rx_bytes").read_text(encoding="ascii"))
        odeslani = int(Path(f"/sys/class/net/{zarizeni}/statistics/tx_bytes").read_text(encoding="ascii"))
    except (OSError, ValueError):
        return {"cteni": "0", "zapis": "0", "teplota": _teplota_cpu()}
    ted = time.monotonic()
    with _rychlost_zamek:
        minule = _rychlost_minule
        stejny = minule["zarizeni"] == zarizeni and minule["cas"] > 0
        dt = ted - minule["cas"] if stejny else 0
        stary_prijem = minule["prijem"]
        stare_odeslani = minule["odeslani"]
        minule["zarizeni"] = zarizeni
        minule["cas"] = ted
        minule["prijem"] = prijem
        minule["odeslani"] = odeslani
        if (
            not stejny
            or dt < 0.3
            or dt > 5
            or prijem < stary_prijem
            or odeslani < stare_odeslani
        ):
            return {"cteni": "0", "zapis": "0", "teplota": _teplota_cpu()}
        cteni = (odeslani - stare_odeslani) / dt
        zapis = (prijem - stary_prijem) / dt
    return {"cteni": _text_rychlosti(cteni), "zapis": _text_rychlosti(zapis), "teplota": _teplota_cpu()}


def _teplota_cpu():
    try:
        hodnota = int(Path("/sys/class/thermal/thermal_zone0/temp").read_text(encoding="ascii")) / 1000
    except (OSError, ValueError):
        return ""
    return f"{hodnota:.1f} °C"


def prehled():
    sit_data = sit()
    lan = sit_data.get("lan") or {}
    wifi = sit_data.get("wifi") or {}
    if sit_data.get("kabel"):
        spojeni = "kabel"
        adresa = lan.get("adresa") or ""
    elif wifi.get("adresa"):
        spojeni = "Wi-Fi"
        adresa = wifi.get("adresa") or ""
    else:
        spojeni = "není připojeno"
        adresa = ""
    with open("/proc/uptime", encoding="ascii") as handle:
        sekundy = int(float(handle.read().split()[0]))
    hodiny, zbytek = divmod(sekundy, 3600)
    minuty = zbytek // 60
    radky_disku = disky().get("disky") or []
    karta = next((polozka for polozka in radky_disku if polozka.get("systemovy")), None)
    datove = [polozka for polozka in radky_disku if not polozka.get("systemovy")]
    if not datove:
        datove_vystup = [{"nazev": "Datový disk", "volno": "", "smart": "", "poznamka": "ještě není"}]
    else:
        datove_vystup = []
        for disk in datove:
            nazev = disk.get("model") if len(datove) > 1 and disk.get("model") else (disk.get("nazev") or "Disk")
            poznamka = disk.get("poznamka") or ""
            if disk.get("zrcadlo") and disk.get("stav_text"):
                poznamka = (disk["stav_text"] + (" " + poznamka if poznamka else "")).strip()
            smart_text = ""
            smart_radky = []
            if disk.get("zrcadlo"):
                for clen in disk.get("cleny_disky") or []:
                    model = clen.get("model") or "Neznámý disk"
                    kratce = _kratky_smart(clen.get("klic") or "")
                    if kratce == "nejde přečíst":
                        smart_radky.append(f"SMART {model} nejde přečíst")
                    else:
                        smart_radky.append(f"SMART {model} {kratce}")
                smart_text = " · ".join(smart_radky)
            elif not disk.get("klic") or disk.get("klic") == "hlavni":
                smart_text = _kratky_smart("")
                if smart_text:
                    smart_radky.append("SMART nejde přečíst" if smart_text == "nejde přečíst" else "SMART " + smart_text)
            datove_vystup.append({
                "nazev": nazev,
                "volno": disk.get("volno") or "",
                "smart": smart_text,
                "smart_cele": bool(disk.get("zrcadlo")),
                "smart_radky": smart_radky,
                "poznamka": poznamka,
                "skladani": bool(disk.get("skladani")),
                "skladani_rychlost": disk.get("skladani_rychlost") or "",
                "skladani_zbyva": disk.get("skladani_zbyva") or "",
            })
    rychlost = rychlost_site()
    return {
        "jmeno": sit_data.get("jmeno") or "",
        "adresa": adresa,
        "spojeni": spojeni,
        "cteni": rychlost["cteni"],
        "zapis": rychlost["zapis"],
        "beh": f"{hodiny} h {minuty} min",
        "teplota": _teplota_cpu(),
        "karta": (karta or {}).get("volno") or "",
        "disky": datove_vystup,
    }


def restartovat():
    _napajeni("reboot")
    return {}


def vypnout():
    _napajeni("poweroff")
    return {}


def _obsazeni_pomer(obsazeno, celkem):
    if not celkem:
        return ""
    return f"{_lidske(obsazeno)} z {_lidske(celkem)}"


import sdileni as _sdileni

_nacti_slozky = _sdileni._nacti_slozky
_uloz_slozky = _sdileni._uloz_slozky
_klic_slozky = _sdileni._klic_slozky
_koren_slozek = _sdileni._koren_slozek
_cesta_slozky = _sdileni._cesta_slozky
_pravo_kanalu = _sdileni._pravo_kanalu
_ucty_kanalu = _sdileni._ucty_kanalu
_samba = _sdileni._samba
slozky = _sdileni.slozky
dopln_slozky_z_disku = _sdileni.dopln_slozky_z_disku
zaloz_slozku = _sdileni.zaloz_slozku
nastav_pravo = _sdileni.nastav_pravo
nastav_prava = _sdileni.nastav_prava
smaz_slozku = _sdileni.smaz_slozku
_odpoj_ftp = _sdileni._odpoj_ftp
_obnov_ftp = _sdileni._obnov_ftp
_priprav_ftp = _sdileni._priprav_ftp

from sit import (
    nastav_adresu,
    nastav_jmeno,
    nastav_obecne,
    sit,
    srovnej_sit,
    wifi_pripoj,
    wifi_site,
)
