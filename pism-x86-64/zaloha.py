"""Export nastavení PISM. Záloha není kopie operačního systému ani datových disků."""

import base64
import ipaddress
import json
import os
import re
import tempfile
import uuid
from pathlib import Path

import cas
import raid
import sit
import stroj

FORMAT = "pism-konfigurace-1"
MAX_SOUBOR = 2_000_000
NEPLATNA = "Soubor zálohy nebo heslo k záloze není správné."
NEUPLNA = "Konfiguraci nelze úplně zálohovat. Zkontroluj účty a nastavení PISM."
KOLIZE = "Účet ze zálohy se střetává s jiným účtem v Linuxu."
UUID_FS = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
UUID_RAID = re.compile(r"[0-9a-f]{8}(?::[0-9a-f]{8}){3}")
PROFIL = re.compile(r"pism-[A-Za-z0-9_-]{1,24}")
SLUZBY = {"ssh": "ssh", "samba": "smbd", "ftp": "vsftpd"}
IP_KLICE = ("ipv4.method", "ipv4.addresses", "ipv4.gateway", "ipv4.dns", "ipv4.route-metric",
            "ipv4.never-default", "ipv4.ignore-auto-dns", "connection.autoconnect")
SLOZKA_WIFI = sit.WIFI_SLOZKA
HOSTNAME = Path("/etc/hostname")
STAV_OBNOVY = Path("/var/lib/pism-obnova/stav.json")


def _chyba():
    return stroj.StrojChyba(NEPLATNA)


def _dict(data):
    if not isinstance(data, dict):
        raise _chyba()
    return data


def _text(data, mez=200):
    if not isinstance(data, str) or len(data) > mez or any(z in data for z in ("\r", "\n", "\0")):
        raise _chyba()
    return data


def _vyber(data, moznosti):
    if data not in moznosti:
        raise _chyba()
    return data


def _bool(data):
    if type(data) is not bool:
        raise _chyba()
    return data


def _json(cesta, vychozi=None):
    return json.loads(cesta.read_text(encoding="utf-8")) if cesta.is_file() else vychozi


def _heslo(heslo):
    if not isinstance(heslo, str) or not heslo or len(heslo) > 1024:
        raise stroj.StrojChyba("Zadej heslo k záloze.")
    return heslo.encode("utf-8")


def _sifra(heslo, sul):
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    klic = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=sul, iterations=600_000).derive(heslo)
    return Fernet(base64.urlsafe_b64encode(klic))


def _zabal(obsah, heslo):
    heslo = _heslo(heslo)
    sul = os.urandom(16)
    token = _sifra(heslo, sul).encrypt(json.dumps(obsah, ensure_ascii=False).encode("utf-8"))
    vysledek = json.dumps({"format": FORMAT, "sul": base64.b64encode(sul).decode(), "obsah": token.decode()})
    if len(vysledek) > MAX_SOUBOR:
        raise stroj.StrojChyba("Soubor zálohy je příliš velký.")
    return vysledek


def _rozbal(soubor, heslo):
    from cryptography.fernet import InvalidToken
    heslo = _heslo(heslo)
    if not isinstance(soubor, str) or len(soubor) > MAX_SOUBOR:
        raise _chyba()
    try:
        obal = _dict(json.loads(soubor))
        if obal["format"] != FORMAT:
            raise _chyba()
        sul = base64.b64decode(obal["sul"], validate=True)
        if len(sul) != 16:
            raise _chyba()
        return _dict(json.loads(_sifra(heslo, sul).decrypt(obal["obsah"].encode("ascii"))))
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError, InvalidToken) as chyba:
        raise _chyba() from chyba


def _jmeno_uctu(jmeno):
    jmeno = _text(jmeno, 21)
    if jmeno in stroj.ZAKAZANE or not stroj.JMENO_UCTU.fullmatch(jmeno):
        raise _chyba()
    return jmeno


def _samba_ucty():
    vypis = stroj._beh(["pdbedit", "-L", "-w"], cas=30).stdout
    return {casti[0]: casti[3].upper() for r in vypis.splitlines()
            if len(casti := r.split(":")) >= 5 and re.fullmatch(r"[a-fA-F0-9]{32}", casti[3])}


def _linux_heslo(jmeno):
    vypis = stroj._beh(["getent", "shadow", jmeno], cas=8).stdout.split(":")
    if len(vypis) < 3 or vypis[0] != jmeno:
        raise stroj.StrojChyba(NEUPLNA)
    return vypis[1]


def _sber_uctu(ucty):
    samba = _samba_ucty()
    return {jmeno: {"linux": _linux_heslo(jmeno), "samba": samba.get(jmeno, "")}
            for jmeno in map(_jmeno_uctu, ucty)}


def _over_ucty(data):
    ucty = _dict(data["ucty"])
    pristup = _dict(data["pristup"])
    if not ucty or len(ucty) > 512 or set(pristup) != set(ucty):
        raise _chyba()
    vysledek = {}
    for jmeno, polozka in ucty.items():
        _jmeno_uctu(jmeno)
        polozka = _dict(polozka)
        typ = _vyber(polozka.get("typ", "spravce" if jmeno == "admin" else "uzivatel"), ("spravce", "uzivatel"))
        aktivni = _bool(polozka.get("aktivni", True))
        otisk = _text(polozka["heslo"], 64)
        sul = _text(polozka["sul"], 128)
        if polozka.get("zmenit_heslo") or not re.fullmatch(r"[0-9a-f]{64}", otisk) or not sul:
            raise _chyba()
        linux = _text(_dict(pristup[jmeno])["linux"], 255)
        samba = _text(pristup[jmeno]["samba"], 32)
        if (not re.fullmatch(r"!*\$[A-Za-z0-9./$=,+_-]+", linux) or not re.fullmatch(r"[A-F0-9]{32}", samba)
                or (aktivni and linux.startswith("!"))):
            raise _chyba()
        vysledek[jmeno] = {"typ": typ, "aktivni": aktivni, "heslo": otisk, "sul": sul}
    if not any(z["typ"] == "spravce" and z["aktivni"] for z in vysledek.values()):
        raise _chyba()
    return vysledek


def _over_slozky(slozky, ucty):
    vysledek = {}
    for nazev, zaznam in _dict(slozky).items():
        if nazev == "global" or not stroj.JMENO_SLOZKY.fullmatch(nazev):
            raise _chyba()
        zaznam = _dict(zaznam)
        disk = _text(zaznam.get("disk") or "", 40)
        if disk not in {"", "hlavni", "zrcadlo"} and not UUID_FS.fullmatch(disk):
            raise _chyba()
        prava = {}
        for ucet, pravo in _dict(zaznam.get("prava") or {}).items():
            if ucet not in ucty:
                raise _chyba()
            moznosti = ("", "nic", "cteni", "zapis")
            prava[ucet] = (_vyber(pravo, moznosti) if isinstance(pravo, str)
                           else {kanal: _vyber(_dict(pravo).get(kanal, ""), moznosti)
                                 for kanal in ("slozka", "ftp")})
        vysledek[nazev] = {"disk": disk, "prava": prava}
    return vysledek


def _pripojeni():
    disky = []
    for radek in stroj._radky_fstab():
        casti = radek.split()
        if len(casti) < 8 or casti[6] != "#" or casti[7] not in {
            "pism-svazek", "pism-dalsi", "pism-dalsi-pripojeny", "pism-zrcadlo"
        }:
            continue
        if not casti[0].startswith("UUID="):
            raise stroj.StrojChyba(NEUPLNA)
        disky.append({"uuid": casti[0][5:].lower(), "misto": casti[1], "druh": casti[7]})
    return disky


def _raid_uuid():
    if not raid.MDADM.is_file():
        return ""
    for radek in raid.MDADM.read_text(encoding="utf-8").splitlines():
        if radek.startswith("ARRAY ") and "pism" in radek:
            shoda = re.search(r"\bUUID=([0-9a-fA-F:]+)", radek)
            if shoda:
                return shoda[1].lower()
    return ""


def _radky_disku(disky):
    radky, uuidy, mista = [], set(), set()
    if not isinstance(disky, list) or len(disky) > 128:
        raise _chyba()
    for disk in disky:
        disk = _dict(disk)
        znacka, misto, druh = (_text(disk[klic]) for klic in ("uuid", "misto", "druh"))
        if not UUID_FS.fullmatch(znacka) or znacka in uuidy or misto in mista:
            raise _chyba()
        uuidy.add(znacka)
        mista.add(misto)
        povolene = {"pism-svazek": {str(stroj.MISTO)},
                     "pism-zrcadlo": {str(stroj.MISTO), str(raid.RAID_MISTO)},
                     "pism-dalsi": {str(stroj.DALSI_KOREN / znacka[:8])},
                     "pism-dalsi-pripojeny": {str(stroj.DALSI_KOREN / znacka)}}
        if misto not in povolene.get(druh, set()):
            raise _chyba()
        volby = "defaults,nofail,noatime,nodev,nosuid,noexec,x-systemd.device-timeout=8s"
        radky.append(f"UUID={znacka} {misto} ext4 {volby} 0 2 # {druh}")
    return radky


def _lan_profil():
    nazev = sit._aktivni_pripojeni(sit.lan_rozhrani())
    if nazev:
        return nazev
    profily = stroj._beh(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"], cas=8).stdout
    for radek in profily.splitlines():
        casti = sit._pole_nmcli(radek)
        if len(casti) == 2 and casti[1] in {"802-3-ethernet", "ethernet"}:
            return casti[0]
    return ""


def _nm_hodnota(nazev, klic, tajne=False):
    prepinace = ["--show-secrets"] if tajne else []
    return stroj._beh(
        ["nmcli", *prepinace, "--escape", "no", "-g", klic, "connection", "show", "id", nazev],
        cas=8, prostredi={"LC_ALL": "C"},
    ).stdout.rstrip("\n")


def _stav_ipv4(nazev):
    return {klic: _nm_hodnota(nazev, klic).strip() for klic in IP_KLICE}


def _sber_site():
    lan = _lan_profil()
    wifi = {}
    profily = {nazev: nazev for nazev in sit._wifi_profily() if PROFIL.fullmatch(nazev)}
    posledni = sit._vybrana_wifi()
    aktivni = sit._aktivni_pripojeni(sit.wifi_rozhrani())
    for nazev in (aktivni, posledni):
        if nazev and nazev not in profily:
            i = 1
            while f"pism-obnovena-wifi-{i}" in profily.values():
                i += 1
            profily[nazev] = f"pism-obnovena-wifi-{i}"
    for nazev, cil in profily.items():
        klic = _nm_hodnota(nazev, "802-11-wireless-security.key-mgmt")
        if klic == "--":
            klic = ""
        wifi[cil] = {"ssid": _nm_hodnota(nazev, "802-11-wireless.ssid"), "sprava": klic,
                       "heslo": _nm_hodnota(nazev, "802-11-wireless-security.psk", True) if klic else "",
                       "ipv4": _stav_ipv4(nazev)}
    return {"jmeno": HOSTNAME.read_text(encoding="utf-8").strip(),
            "lan": _stav_ipv4(lan) if lan else {}, "wifi": wifi,
            "posledni": profily.get(posledni or aktivni, "")}


def _ipv4(data):
    data = _dict(data)
    if not data:
        return {}
    vysledek = {klic: _text(data.get(klic, ""), 512) for klic in IP_KLICE}
    for klic, hodnota in vysledek.items():
        if hodnota == "--":
            vysledek[klic] = ""
    _vyber(vysledek["ipv4.method"], ("auto", "manual", "disabled", "link-local", "shared"))
    adresy = vysledek["ipv4.addresses"]
    if vysledek["ipv4.method"] == "manual" and not adresy:
        raise _chyba()
    for adresa in re.split(r"[\s,;]+", adresy) if adresy else []:
        ipaddress.IPv4Interface(adresa)
    brana = vysledek["ipv4.gateway"]
    if brana:
        ipaddress.IPv4Address(brana)
    dns = vysledek["ipv4.dns"]
    for adresa in re.split(r"[\s,;]+", dns) if dns else []:
        ipaddress.IPv4Address(adresa)
    metrika = vysledek["ipv4.route-metric"]
    if metrika and not re.fullmatch(r"-1|[0-9]{1,10}", metrika):
        raise _chyba()
    for klic in ("ipv4.never-default", "ipv4.ignore-auto-dns", "connection.autoconnect"):
        _vyber(vysledek[klic], ("yes", "no", "true", "false", ""))
    return vysledek


def _wifi_profily(data):
    vysledek = {}
    for nazev, profil in _dict(data).items():
        if not PROFIL.fullmatch(nazev):
            raise _chyba()
        profil = _dict(profil)
        ssid = _text(profil["ssid"], 32)
        if not 1 <= len(ssid.encode("utf-8")) <= 32:
            raise _chyba()
        sprava = _vyber(profil["sprava"], ("", "wpa-psk", "sae"))
        heslo = _text(profil["heslo"], 64)
        if bool(sprava) != bool(heslo):
            raise _chyba()
        vysledek[nazev] = (ssid, sprava, heslo, _ipv4(profil["ipv4"]))
    return vysledek


def _keyfile(nazev, druh, ip, wifi=None):
    radky = ["[connection]", "id=" + nazev, "uuid=" + str(uuid.uuid4()), "type=" + druh,
             "autoconnect=" + ("false" if ip.get("connection.autoconnect") in {"no", "false"} else "true")]
    if wifi:
        ssid, sprava, heslo = wifi
        # SSID jako bajtový seznam zachová mezery i znaky, které mají v keyfile jiný význam.
        radky.extend(["", "[wifi]", "mode=infrastructure", "ssid=" + ";".join(map(str, ssid.encode("utf-8"))) + ";"])
        if sprava:
            psk = sit._wifi_hodnota(heslo)
            psk = r"\s" * (len(psk) - len(psk.lstrip(" "))) + psk.lstrip(" ")
            radky.extend(["", "[wifi-security]", "key-mgmt=" + sprava, "psk=" + psk])
    else:
        rozhrani = sit.lan_rozhrani()
        if rozhrani:
            radky.append("interface-name=" + _text(rozhrani, 32))
        radky.extend(["", "[ethernet]"])
    radky.extend(["", "[ipv4]", "method=" + ip.get("ipv4.method", "auto")])
    for i, adresa in enumerate(filter(None, re.split(r"[\s,;]+", ip.get("ipv4.addresses", ""))), 1):
        radky.append(f"address{i}={adresa}")
    for klic in ("gateway", "route-metric", "never-default", "ignore-auto-dns"):
        hodnota = ip.get("ipv4." + klic)
        if hodnota:
            radky.append(klic + "=" + {"yes": "true", "no": "false"}.get(hodnota, hodnota))
    if ip.get("ipv4.dns"):
        radky.append("dns=" + ";".join(re.split(r"[\s,;]+", ip["ipv4.dns"])) + ";")
    return "\n".join(radky + ["", "[ipv6]", "method=auto", ""]).encode("utf-8")


def _cti_certifikat():
    cesty = (stroj.DATA / "pism.crt", stroj.DATA / "pism.key", stroj.DATA / "pism.cert.json")
    if not all(cesta.is_file() for cesta in cesty):
        return None
    return {"cert": cesty[0].read_text(encoding="ascii"), "klic": cesty[1].read_text(encoding="ascii"),
            "identita": _json(cesty[2])}


def _over_certifikat(cert):
    if cert is None:
        return None
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    c = _dict(cert)
    if any(not isinstance(c[k], str) or len(c[k]) > 20000 for k in ("cert", "klic")):
        raise _chyba()
    certifikat = x509.load_pem_x509_certificate(c["cert"].encode("ascii"))
    klic = serialization.load_pem_private_key(c["klic"].encode("ascii"), password=None)
    format_klice = (serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    if klic.public_key().public_bytes(*format_klice) != certifikat.public_key().public_bytes(*format_klice):
        raise _chyba()
    identita = _dict(c["identita"])
    jmeno = _text(identita["jmeno"])
    adresy = identita["adresy"]
    if not isinstance(adresy, list) or len(adresy) > 64:
        raise _chyba()
    for adresa in adresy:
        ipaddress.ip_address(adresa)
    return {"cert": c["cert"].encode("ascii"), "klic": c["klic"].encode("ascii"),
            "identita": {"jmeno": jmeno, "adresy": adresy}}


def _over_obsah(data):
    try:
        ucty = _over_ucty(data)
        slog = _over_slozky(data["slozky"], ucty)
        site = _dict(data["sit"])
        if not stroj.JMENO_ZARIZENI.fullmatch(_text(site["jmeno"], 32)):
            raise _chyba()
        lan = _ipv4(site["lan"])
        wifi = _wifi_profily(site["wifi"])
        _vyber(_text(site["posledni"]), ("", *wifi))
        casove = _dict(data["cas"])
        _bool(casove["ntp"])
        pasmo = _text(casove["pasmo"], 128)
        if not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*", pasmo):
            raise _chyba()
        server = _text(casove["server"], 253)
        if server and not cas.ADRESA.fullmatch(server):
            raise _chyba()
        sluzby = _dict(data["sluzby"])
        if set(sluzby) != set(SLUZBY):
            raise _chyba()
        for stav in sluzby.values():
            _bool(stav)
        raid_uuid = _text(data["raid"], 40)
        if raid_uuid and not UUID_RAID.fullmatch(raid_uuid):
            raise _chyba()
        mimo = data["mimo"]
        if not isinstance(mimo, list) or len(mimo) > 128:
            raise _chyba()
        for znacka in mimo:
            znacka = _text(znacka, 64)
            if not (UUID_FS.fullmatch(znacka) or UUID_RAID.fullmatch(znacka)):
                raise _chyba()
        vetrak = data["vetrak"]
        if vetrak is not None:
            vetrak = _dict(vetrak)
            _vyber(vetrak["pin"], stroj.PINY_VETRAKU)
            _vyber(vetrak["rezim"], ("rucne", "krivka"))
            _vyber(vetrak["procent"], range(0, 101, 10))
            kroky = vetrak["krivka"]
            if not isinstance(kroky, list) or not 1 <= len(kroky) <= 71:
                raise _chyba()
            for krok in kroky:
                _vyber(_dict(krok)["teplota"], range(20, 91))
                _vyber(krok["procent"], stroj.VYKONY_KRIVKY_VETRAKU)
            vetrak = {"pin": vetrak["pin"], "rezim": vetrak["rezim"], "procent": vetrak["procent"],
                      "krivka": [{"teplota": k["teplota"], "procent": k["procent"]} for k in kroky]}
        return {**data, "ucty": ucty, "slozky": slog,
                "certifikat": _over_certifikat(data["certifikat"]), "lan": lan, "wifi": wifi,
                "fstab": _radky_disku(data["disky"]), "vetrak": vetrak,
                "jazyk": _vyber(data["jazyk"], ("cs", "en"))}
    except (ValueError, TypeError, KeyError, AttributeError) as chyba:
        raise _chyba() from chyba


def exportuj(heslo, jazyk):
    _heslo(heslo)
    if len(heslo) < 12:
        raise stroj.StrojChyba("Heslo k záloze musí mít alespoň 12 znaků.")
    try:
        ucty = _json(stroj.DATA / "uzivatele.json", {})
        hodiny = cas.stav()
        data = {"ucty": ucty, "pristup": _sber_uctu(ucty), "slozky": _json(stroj.SOUBOR_SLOZEK, {}),
                "vetrak": _json(stroj.SOUBOR_VETRAKU), "mimo": stroj.mimo_zrcadla(),
                "disky": _pripojeni(), "raid": _raid_uuid(), "sit": _sber_site(),
                "sluzby": {p["id"]: p["zapnuto"] for p in stroj.sluzby()["polozky"]},
                "cas": {"pasmo": hodiny["pasmo"], "ntp": hodiny["ntp"], "server": cas._adresa_ze_souboru()},
                "certifikat": _cti_certifikat(), "jazyk": jazyk}
        _over_obsah(data)
        return {"soubor": _zabal(data, heslo)}
    except (OSError, ValueError, stroj.StrojChyba) as chyba:
        raise stroj.StrojChyba(NEUPLNA) from chyba


def _uloz(cesta, obsah, prava=0o600):
    if obsah is None:
        cesta.unlink(missing_ok=True)
        return
    cesta.parent.mkdir(parents=True, exist_ok=True)
    fd, docasny = tempfile.mkstemp(prefix=".pism-obnova-", dir=cesta.parent)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(obsah)
            file.flush()
            os.fsync(file.fileno())
        if cesta.parent == stroj.DATA and hasattr(os, "chown"):
            vlastnik = stroj.DATA.stat()
            os.chown(docasny, vlastnik.st_uid, vlastnik.st_gid)
        os.chmod(docasny, prava)
        os.replace(docasny, cesta)
    finally:
        Path(docasny).unlink(missing_ok=True)


def _men_zapis(zpet, cesta, obsah, prava=0o600):
    pred = cesta.read_bytes() if cesta.is_file() else None
    stara_prava = cesta.stat().st_mode & 0o777 if pred is not None else prava
    zpet.append((_uloz, cesta, pred, stara_prava))
    _uloz(cesta, obsah, prava)


def _json_bajty(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _nastav_sambu(ucty, aktivni):
    if not ucty:
        return
    with tempfile.TemporaryDirectory(prefix="pism-samba-") as slozka:
        cil = Path(slozka) / "ucty"
        text = "".join(f"{jmeno}:{stroj._linux_uid(jmeno)}:{'X' * 32}:{nt}:"
                       f"[U{' ' if aktivni.get(jmeno) else 'D'}         ]:LCT-00000000:\n"
                       for jmeno, nt in ucty.items())
        _uloz(cil, text.encode("ascii"))
        stroj._beh(["pdbedit", "-i", f"smbpasswd:{cil}"], cas=60)
    realne = _samba_ucty()
    if any(realne.get(jmeno) != nt for jmeno, nt in ucty.items()):
        # Některé verze při importu nepřepisují stávající záznamy.
        for jmeno, nt in ucty.items():
            if jmeno in realne and realne[jmeno] != nt:
                stroj._beh(["pdbedit", "-x", "-u", jmeno], cas=15)
        with tempfile.TemporaryDirectory(prefix="pism-samba-") as slozka:
            cil = Path(slozka) / "ucty"
            _uloz(cil, text.encode("ascii"))
            stroj._beh(["pdbedit", "-i", f"smbpasswd:{cil}"], cas=60)
        realne = _samba_ucty()
        if any(realne.get(jmeno) != nt for jmeno, nt in ucty.items()):
            raise stroj.StrojChyba(NEUPLNA)
    for jmeno in ucty:
        stroj._beh(["smbpasswd", "-e" if aktivni.get(jmeno) else "-d", jmeno], cas=12)


def _nastav_linux(ucty):
    if ucty:
        stroj._beh(["chpasswd", "-e"], vstup="".join(f"{j}:{h}\n" for j, h in ucty.items()), cas=30)


def _vrat_sambu(stara, aktivni, nove):
    existuji = _samba_ucty()
    for jmeno in nove:
        if jmeno in existuji:
            stroj._beh(["pdbedit", "-x", "-u", jmeno], cas=15)
    _nastav_sambu(stara, aktivni)


def _smaz_noveho(jmeno):
    if stroj._linux_uid(jmeno) is not None:
        try:
            if jmeno in _samba_ucty():
                stroj._beh(["pdbedit", "-x", "-u", jmeno], cas=15)
        finally:
            stroj._beh(["userdel", jmeno], cas=15)


def _ucty_obnov(zpet, ucty, pristup, puvodni):
    stara_samba = _samba_ucty()
    stary_linux = {}
    for jmeno in set(ucty) | set(puvodni):
        _jmeno_uctu(jmeno)
        uid = stroj._linux_uid(jmeno)
        if jmeno not in puvodni and (uid is not None or jmeno in stara_samba):
            raise stroj.StrojChyba(KOLIZE)
        if uid is not None and (uid < 1000 or stroj._cizi_linux_ucet(jmeno)):
            raise stroj.StrojChyba(KOLIZE)
        if uid is not None:
            stary_linux[jmeno] = _linux_heslo(jmeno)
    stroj._skupina()
    for jmeno in ucty:
        if jmeno not in stary_linux:
            zpet.append((_smaz_noveho, jmeno))
            stroj._beh(["useradd", "-M", "-s", "/usr/sbin/nologin", "-G", stroj.SKUPINA, jmeno], cas=15)
    zpet.append((_nastav_linux, stary_linux))
    zpet.append((_vrat_sambu, {j: stara_samba[j] for j in puvodni if j in stara_samba},
                 {j: z.get("aktivni", True) for j, z in puvodni.items()},
                 set(ucty) & set(stary_linux) - set(stara_samba)))
    for jmeno in set(puvodni) - set(ucty):
        if jmeno in stary_linux and not stary_linux[jmeno].startswith("!"):
            stroj._beh(["usermod", "-L", jmeno], cas=15)
        if jmeno in stara_samba:
            stroj._beh(["smbpasswd", "-d", jmeno], cas=15)
    linux = {j: h["linux"] for j, h in pristup.items()}
    samba = {j: h["samba"] for j, h in pristup.items()}
    aktivni = {j: z["aktivni"] for j, z in ucty.items()}
    _nastav_linux({j: h if aktivni[j] or h.startswith("!") else "!" + h for j, h in linux.items()})
    _nastav_sambu(samba, aktivni)


def _sluzba(jednotka, zapnuta, bezi):
    stroj._beh(["systemctl", "enable" if zapnuta else "disable", jednotka], cas=30)
    stroj._beh(["systemctl", "start" if bezi else "stop", jednotka], cas=30)


def _fstab_priprav(radky):
    nove = [r for r in stroj._radky_fstab() if not re.search(r"\s# pism-(?:svazek|dalsi(?:-pripojeny)?|zrcadlo|ftp)\s*$", r)]
    puvodni = {p["uuid"]: p["misto"] for p in _pripojeni()}
    bloky = stroj._blokova() if radky else []
    for radek in radky:
        casti = radek.split()
        znacka = casti[0][5:]
        misto = Path(casti[1])
        if misto.is_symlink() or misto.parent.is_symlink():
            raise stroj.StrojChyba("Místo pro připojení oddílu už je obsazené.")
        if any((e := existujici.split()) and not e[0].startswith("#") and len(e) >= 2
               and (e[0] == casti[0] or e[1] == casti[1]) for existujici in nove):
            raise stroj.StrojChyba("Místo pro připojení oddílu už je obsazené.")
        zarizeni = set()
        for disk in bloky:
            for oddil in stroj._potomci(disk):
                if str(oddil.get("uuid") or "").lower() != znacka:
                    continue
                zarizeni.add(oddil.get("name"))
                pripoje = stroj._pripoje_bloku(oddil)
                stary_cil = puvodni.get(znacka)
                if (len(zarizeni) > 1 or oddil.get("fstype") != "ext4" or any(
                        p != stary_cil and not (stary_cil and p.startswith(str(stroj.MISTO / "ftp") + "/"))
                        for p in pripoje)):
                    raise stroj.StrojChyba("Místo pro připojení oddílu už je obsazené.")
    return ("\n".join(nove + radky) + "\n").encode("utf-8")


def _spusteni():
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    except OSError:
        return ""


def _stav_obnovy():
    return STAV_OBNOVY


def ceka_na_restart():
    zaznam = _json(_stav_obnovy())
    return bool(zaznam and zaznam.get("start") == _spusteni())


def obnov(soubor, heslo):
    plan = _over_obsah(_rozbal(soubor, heslo))
    if plan["cas"]["pasmo"] not in cas._pasma_seznam():
        raise _chyba()
    zpet = []
    jednotky = {}
    try:
        for jednotka in ("ssh", "smbd", "nmbd", "vsftpd"):
            if stroj._jednotka_zapnuta(jednotka) or stroj._jednotka_bezi(jednotka):
                jednotky[jednotka] = (stroj._jednotka_zapnuta(jednotka), stroj._jednotka_bezi(jednotka))
        fstab = _fstab_priprav(plan["fstab"])
        puvodni = _json(stroj.DATA / "uzivatele.json", {})
        for jednotka in ("smbd", "nmbd", "vsftpd"):
            if jednotka in jednotky:
                zpet.append((_sluzba, jednotka, *jednotky[jednotka]))
                _sluzba(jednotka, False, False)
        _ucty_obnov(zpet, plan["ucty"], plan["pristup"], puvodni)
        _men_zapis(zpet, stroj.DATA / "uzivatele.json", _json_bajty(plan["ucty"]))
        _men_zapis(zpet, stroj.SOUBOR_SLOZEK, _json_bajty(plan["slozky"]))
        _men_zapis(zpet, stroj.SOUBOR_MIMO, _json_bajty({"zrcadla": plan["mimo"]}))
        _men_zapis(zpet, stroj.SOUBOR_VETRAKU, _json_bajty(plan["vetrak"]) if plan["vetrak"] else None)
        _men_zapis(zpet, stroj.FSTAB, fstab, 0o644)
        mdadm = raid.MDADM.read_text(encoding="utf-8").splitlines() if raid.MDADM.is_file() else []
        mdadm = [radek for radek in mdadm if not (radek.startswith("ARRAY ") and "pism" in radek)]
        if plan["raid"]:
            mdadm.append(f"ARRAY /dev/md/pism metadata=1.2 UUID={plan['raid']}")
        _men_zapis(zpet, raid.MDADM, ("\n".join(mdadm) + "\n").encode(), 0o644)
        _men_zapis(zpet, HOSTNAME, (plan["sit"]["jmeno"] + "\n").encode(), 0o644)
        hosts = stroj.HOSTS.read_text(encoding="utf-8").splitlines()
        hosts = [r for r in hosts if not r.startswith("127.0.1.1")]
        hosts.append("127.0.1.1\t" + plan["sit"]["jmeno"])
        _men_zapis(zpet, stroj.HOSTS, ("\n".join(hosts) + "\n").encode(), 0o644)
        if plan["lan"]:
            lan = _lan_profil()
            if lan:
                zpet.append((sit._zapis_pripojeni, lan, list(_ipv4(_stav_ipv4(lan)).items())))
                sit._zapis_pripojeni(lan, list(plan["lan"].items()))
            else:
                _men_zapis(zpet, SLOZKA_WIFI / "pism_obnova_lan.nmconnection",
                           _keyfile("pism_obnova_lan", "ethernet", plan["lan"]))
        for soubor_wifi in SLOZKA_WIFI.glob("pism-*.nmconnection"):
            if PROFIL.fullmatch(soubor_wifi.stem) and soubor_wifi.stem not in plan["wifi"]:
                _men_zapis(zpet, soubor_wifi, None)
        for nazev, (ssid, sprava, klic, ip) in plan["wifi"].items():
            _men_zapis(zpet, SLOZKA_WIFI / (nazev + ".nmconnection"), _keyfile(nazev, "wifi", ip, (ssid, sprava, klic)))
        posledni = plan["sit"]["posledni"]
        _men_zapis(zpet, sit.PAMET_WIFI, (posledni + "\n").encode() if posledni else None)
        adresa = plan["cas"]["server"]
        _men_zapis(zpet, cas.NASTAVENI, ("[Time]\nNTP=" + adresa + "\n").encode() if adresa else None, 0o644)
        cert = plan["certifikat"]
        cert = {"cert": cert["cert"].decode("ascii"), "klic": cert["klic"].decode("ascii"),
                "identita": cert["identita"]} if cert else None
        _men_zapis(zpet, _stav_obnovy(), _json_bajty({"start": _spusteni(), "cas": plan["cas"],
                    "sluzby": plan["sluzby"], "sdileni": sorted({r["disk"] or "hlavni" for r in plan["slozky"].values()}),
                    "pripojeno": None, "certifikat": cert}))
    except (OSError, ValueError, stroj.StrojChyba) as chyba:
        vratilo_se = True
        for funkce, *argumenty in reversed(zpet):
            try:
                funkce(*argumenty)
            except (OSError, ValueError, stroj.StrojChyba):
                vratilo_se = False
        if not vratilo_se:
            raise stroj.StrojChyba("Obnova selhala a část změn se nepodařilo vrátit.") from chyba
        if isinstance(chyba, stroj.StrojChyba) and str(chyba) == KOLIZE:
            raise
        raise stroj.StrojChyba("Obnovu se nepodařilo dokončit. Původní nastavení bylo vráceno.") from chyba
    return {"jazyk": plan["jazyk"], "restart": True}


def aktivuj_certifikat():
    zaznam = _json(_stav_obnovy())
    if not zaznam or zaznam.get("start") == _spusteni() or not zaznam.get("certifikat"):
        return
    cert = _over_certifikat(zaznam["certifikat"])
    _uloz(stroj.DATA / "pism.key", cert["klic"])
    _uloz(stroj.DATA / "pism.crt", cert["cert"], 0o644)
    _uloz(stroj.DATA / "pism.cert.json", _json_bajty(cert["identita"]), 0o644)
    zaznam.pop("certifikat")
    _uloz(_stav_obnovy(), _json_bajty(zaznam))


def dokoncit_obnovu():
    zaznam = _json(_stav_obnovy())
    if not zaznam or zaznam.get("start") == _spusteni():
        return {}
    if zaznam.get("certifikat"):
        return {}
    sluzby = zaznam["sluzby"]
    dostupne = {r["klic"] for r in stroj.mista_pro_slozky()}
    ocekavane = set(zaznam["sdileni"])
    soucasne = sorted(dostupne & ocekavane)
    poprve = zaznam.get("pripojeno") is None
    ftp_ceka = zaznam.get("ftp_ceka", sluzby["ftp"])
    if poprve:
        hodiny = zaznam["cas"]
        cas.nastav_pasmo(hodiny["pasmo"])
        cas.nastav_zdroj(hodiny["ntp"])
        if sluzby["ssh"]:
            stroj._balicek("openssh-server")
        for sluzba, jednotka in SLUZBY.items():
            stav = sluzby[sluzba]
            if sluzba == "ftp" and stav:
                continue
            if stav or stroj._jednotka_zapnuta(jednotka) or stroj._jednotka_bezi(jednotka):
                if sluzba == "samba" and stav:
                    stroj._samba()
                stroj.nastav_sluzbu(sluzba, stav)
    elif soucasne != zaznam.get("pripojeno"):
        if stroj._jednotka_zapnuta("smbd"):
            stroj._samba()
        elif sluzby["ftp"] and not ftp_ceka:
            stroj._obnov_ftp()
    if ftp_ceka and (dostupne or stroj.MISTO.is_mount()):
        stroj.nastav_sluzbu("ftp", True)
        ftp_ceka = False
    if ocekavane <= dostupne and not ftp_ceka:
        _stav_obnovy().unlink(missing_ok=True)
    elif soucasne != zaznam.get("pripojeno") or zaznam.get("ftp_ceka") != ftp_ceka:
        zaznam["pripojeno"] = soucasne
        zaznam["ftp_ceka"] = ftp_ceka
        _uloz(_stav_obnovy(), _json_bajty(zaznam))
    return {}
