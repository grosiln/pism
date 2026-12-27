# -*- coding: utf-8 -*-
"""Zkoušky rozpoznání disků. Na skutečný disk nesahá."""

import importlib.util
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "pism"))

import napoveda
import raid
import stroj


def disk(jmeno, tran="", deti=None, velikost=1000):
    return {
        "name": jmeno,
        "type": "disk",
        "tran": tran,
        "size": velikost,
        "mountpoint": "",
        "fstype": "",
        "children": deti or [],
    }


def oddil(jmeno, mount="", fstype=""):
    return {
        "name": jmeno,
        "type": "part",
        "tran": "",
        "size": 100,
        "mountpoint": mount,
        "fstype": fstype,
        "children": [],
    }


def zkus_nabidku(modul):
    a = oddil("sda1", fstype="ext4")
    b = oddil("sda2", fstype="ext4")
    a["uuid"] = "11111111-1111-1111-1111-111111111111"
    b["uuid"] = "22222222-2222-2222-2222-222222222222"
    dvojice = disk("sda", "sata", [a, b])
    prazdny = disk("sdb", "usb")
    cizi = disk("sdc", "usb", [oddil("sdc1", fstype="ntfs"), oddil("sdc2", fstype="exfat")])
    system = disk("sdd", "sata", [oddil("sdd1", "/mnt/kopie", "ext4")])
    system["children"][0]["mountpoints"] = ["/mnt/kopie", "/"]
    zrcadlo = disk("sde", "sata", [oddil("sde1", fstype="linux_raid_member")])
    vadny = disk("sdf", "usb")
    c = oddil("sdg1", fstype="ext4")
    d = oddil("sdh1", fstype="ext4")
    c["uuid"] = "33333333-3333-3333-3333-333333333333"
    d["uuid"] = "44444444-4444-4444-4444-444444444444"
    jeden = disk("sdg", "usb", [c])
    bez_slozek = disk("sdh", "usb", [d])
    bloky = [dvojice, prazdny, cizi, system, zrcadlo, vadny, jeden, bez_slozek]

    def cteni(jmeno):
        if jmeno == "sdf":
            raise OSError("I/O")

    def otisk(jmeno):
        polozka = next(p for blok in bloky for p in modul._potomci(blok) if p["name"] == jmeno)
        return polozka.get("fstype", ""), polozka.get("uuid", "")

    with TemporaryDirectory() as slozka:
        koren = Path(slozka)
        with (
            patch.object(modul, "FSTAB", koren / "fstab"),
            patch.object(modul, "DALSI_KOREN", koren / "disky"),
            patch.object(modul, "_blokova", return_value=bloky),
            patch.object(modul, "_cteni_zarizeni", side_effect=cteni) as cti,
            patch.object(modul, "_otisk_fs", side_effect=otisk) as metadata,
            patch.object(modul, "_over_cteni_ext4", side_effect=lambda cesta: cesta.name != "sdh1") as zkus_ext4,
            patch.object(modul, "_ma_slozky_pism", return_value=True) as struktura,
            patch.object(modul, "_vlastnik"),
            patch.object(modul, "_volno", return_value="1 KB"),
            patch.object(modul, "disky", return_value={"disky": []}),
            patch.object(modul, "_beh") as prikaz,
        ):
            nabidka = {p["jmeno"]: p for p in modul.disky_k_pridani()["kandidati"]}
            assert {"sda", "sdb", "sdc", "sdf", "sdg", "sdh"} == nabidka.keys()
            assert not nabidka["sda"]["oddily"] and nabidka["sda"]["format"]
            assert "více oddílů" in nabidka["sda"]["hlaseni"]
            assert nabidka["sdb"]["format"] and nabidka["sdc"]["format"] and nabidka["sdh"]["format"]
            assert not nabidka["sdh"]["oddily"] and not nabidka["sdg"]["format"]
            assert [p["uuid"] for p in nabidka["sdg"]["oddily"]] == [c["uuid"]]
            with patch.object(modul, "_zaloz_hlavni") as priprav:
                modul.vytvor_svazek("sda", nabidka["sda"]["totoznost"])
                priprav.assert_called_once_with(dvojice)
            assert nabidka["sdf"]["hlaseni"] and not nabidka["sdf"]["format"]
            assert {volani.args[0] for volani in cti.call_args_list}.isdisjoint({"sdd", "sde"})
            c["fstype"] = ""
            uuid = c.pop("uuid")
            metadata.side_effect = lambda jmeno: ("ext4", uuid) if jmeno == "sdg1" else otisk(jmeno)
            znovu = {p["jmeno"]: p for p in modul.disky_k_pridani()["kandidati"]}
            assert [p["uuid"] for p in znovu["sdg"]["oddily"]] == [uuid]
            c.update(fstype="ext4", uuid=uuid)
            metadata.side_effect = otisk
            prikaz.assert_not_called()
            totoznost = nabidka["sdg"]["totoznost"]
            try:
                modul.vytvor_svazek("sdg", totoznost)
            except modul.StrojChyba:
                pass
            else:
                raise AssertionError("Čitelný disk ext4 nesmí jít formátovat z nabídky Přidat disk")
            try:
                modul.pripoj_datovy_oddil("sdg", ["stará totožnost"], "sdg1", uuid)
            except modul.StrojChyba:
                pass
            else:
                raise AssertionError("Záměna disku se musí odmítnout")
            prikaz.assert_not_called()
            with patch.object(modul, "_uloz_fstab_bez_preruseni", side_effect=OSError):
                try:
                    modul.pripoj_datovy_oddil("sdg", totoznost, "sdg1", uuid)
                except modul.StrojChyba:
                    pass
                else:
                    raise AssertionError("Při chybě zápisu fstab se musí připojení vrátit")
            assert [volani.args[0][0] for volani in prikaz.call_args_list] == ["mount", "umount"]
            prikaz.reset_mock()
            struktura.return_value = False
            try:
                modul.pripoj_datovy_oddil("sdg", totoznost, "sdg1", uuid)
            except modul.StrojChyba:
                pass
            else:
                raise AssertionError("Připojení bez struktury složek nesmí projít")
            assert not modul.FSTAB.exists()
            prikaz.reset_mock()
            struktura.return_value = True
            modul.pripoj_datovy_oddil("sdg", totoznost, "sdg1", uuid)
            prikazy = [volani.args[0] for volani in prikaz.call_args_list]
            assert len(prikazy) == 1 and prikazy[0][0] == "mount" and prikazy[0][-2] == str(modul._cesta_disku("sdg1"))
            misto = modul.DALSI_KOREN / uuid
            assert modul._pripojene_ve_fstab(modul._radky_fstab()) == {uuid: str(misto)}
            c["mountpoint"] = "/jine/misto"
            c["mountpoints"] = ["/jine/misto", str(misto)]
            datovy = modul._seznam_datovych()[0]
            assert datovy["pripojeny_oddil"] == "sdg1" and not datovy["lze_formatovat"]
            zkus_ext4.side_effect = modul.StrojChyba("nečitelné")
            spatny = modul.disky_k_pridani()["kandidati"][0]
            assert spatny["hlaseni"] and not spatny["format"] and not spatny["oddily"]
        koren_slozek = koren / "slozky"
        koren_slozek.mkdir()
        (koren / "lost+found").mkdir()
        (koren_slozek / "global").mkdir()
        assert not modul._ma_slozky_pism(koren)
        (koren_slozek / "data").mkdir()
        assert modul._ma_slozky_pism(koren)


def main():
    chyby = []

    def cekej(podminka, veta):
        if not podminka:
            chyby.append(veta)

    prazdne = set()
    cekej(stroj._vhodny_kandidat(disk("sda", "usb"), prazdne), "USB datový disk má jít přidat")
    cekej(stroj._vhodny_kandidat(disk("sdb", "sata"), prazdne), "SATA datový disk má jít přidat")
    cekej(stroj._vhodny_kandidat(disk("nvme0n1", "nvme"), prazdne), "NVMe datový disk má jít přidat")
    cekej(stroj._vhodny_kandidat(disk("sdc", "sas"), prazdne), "SAS datový disk má jít přidat")
    cekej(stroj._vhodny_kandidat(disk("sdd", ""), prazdne), "Disk bez údaje o připojení má jít přidat")
    cekej(stroj._vhodny_kandidat(disk("mmcblk1", "mmc"), prazdne), "eMMC bez systému má jít přidat")

    system_sata = disk("sda", "sata", [oddil("sda1", "/")])
    system_nvme = disk("nvme0n1", "nvme", [oddil("nvme0n1p1", "/"), oddil("nvme0n1p2", "/boot/efi")])
    system_mmc = disk("mmcblk0", "mmc", [oddil("mmcblk0p1", "/"), oddil("mmcblk0p2", "/boot/firmware")])
    cekej(stroj._je_system(system_sata, prazdne), "Systémový SATA se má poznat")
    cekej(stroj._je_system(system_nvme, prazdne), "Systémový NVMe se má poznat")
    cekej(stroj._je_system(system_mmc, prazdne), "Systémová karta se má poznat")
    cekej(not stroj._vhodny_kandidat(system_sata, prazdne), "Systémový SATA se nemá nabízet")
    cekej(not stroj._vhodny_kandidat(system_nvme, prazdne), "Systémový NVMe se nemá nabízet")
    cekej(not stroj._vhodny_kandidat(system_mmc, prazdne), "Systémová karta se nemá nabízet")

    swap = disk("sdb", "sata", [oddil("sdb1", "", "swap")])
    cekej(stroj._je_system(swap, prazdne), "Swap se má brát jako systém")
    cekej(stroj._je_system(disk("sdc", "usb", [oddil("sdc1")]), {"/dev/sdc1"}), "Swap ze seznamu se má poznat")

    lvm = disk("sdd", "sata", [oddil("sdd1", "", "LVM2_member")])
    cekej(not stroj._vhodny_kandidat(lvm, prazdne), "LVM se nemá nabízet ke smazání")
    cekej(not stroj._vhodny_kandidat(disk("loop0", "usb"), prazdne), "loop se nemá nabízet")
    cekej(not stroj._vhodny_kandidat(disk("zram0", ""), prazdne), "zram se nemá nabízet")
    cekej(not stroj._je_jmeno_disku("zram0"), "zram není skutečný disk")
    cekej(not stroj._vhodny_kandidat(disk("sda", "sata", velikost=0), prazdne), "Prázdná velikost se nemá nabízet")

    cekej(stroj._oddil({"name": "sda"}) == "/dev/sda1", "Oddíl SATA")
    cekej(stroj._oddil({"name": "nvme0n1"}) == "/dev/nvme0n1p1", "Oddíl NVMe")
    cekej(stroj._oddil({"name": "mmcblk0"}) == "/dev/mmcblk0p1", "Oddíl eMMC")
    cekej(stroj._popis_pripojeni("") == "neznámé", "Prázdné připojení")
    cekej(stroj._popis_pripojeni("nvme") == "NVMe", "Popis NVMe")
    cekej(stroj._popis_pripojeni("mmc") == "eMMC", "Mimo Raspberry Pi zůstane eMMC")
    cekej(stroj.slozka_programu() == "pism", "ARM bere složku pism")
    cekej(raid._rodic_disku("sda1") == "sda", "Rodič SATA")
    cekej(raid._rodic_disku("nvme0n1p1") == "nvme0n1", "Rodič NVMe")
    cekej(raid._rodic_disku("mmcblk0p2") == "mmcblk0", "Rodič eMMC")

    stejne = {"name": "sdb", "serial": "ABC", "wwn": "wwn1", "size": "10"}
    cekej(stroj._totoznost(stejne) == ("sdb", "ABC", "wwn1", "10"), "Totožnost disku")

    preklad = (Path(__file__).resolve().parent / "pism" / "web" / "preklad.js").read_text(encoding="utf-8")
    cekej('"SD karta": "SD card"' in preklad, "Chybí angličtina pro SD kartu")
    for cast in napoveda.texty()["casti"]:
        if f'"{cast["nazev"]}"' not in preklad and cast["nazev"] not in {"Síť", "Disky", "Zrcadlo", "Uživatelé", "Sdílené složky", "Služby", "Datum a čas", "Informace o systému", "Napájení", "Zavírání", "Aktualizace PISM", "GrosiStudio", "Darovat", "Licence"}:
            chyby.append("Chybí překlad názvu " + cast["nazev"])
        for veta in cast["odstavce"]:
            if f'"{veta}"' not in preklad:
                chyby.append("Chybí angličtina: " + veta[:80])

    def nacti(slozka, jmeno):
        cesta = Path(__file__).resolve().parent / slozka / f"{jmeno}.py"
        spec = importlib.util.spec_from_file_location(f"{slozka}_{jmeno}", cesta)
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        return modul

    pc = nacti("pism-x86-64", "stroj")
    for modul in (stroj, pc):
        zkus_nabidku(modul)
    cekej(pc.VETEV == "pc", "Počítač je větev pc")
    cekej(pc.slozka_programu() == "pism-x86-64", "Počítač bere svou složku")
    cekej(pc.znacka_stroje() == "PC", "Značka počítače")
    cekej(not pc.je_podporovany_vetrak(), "Na počítači není větrák")
    pc_napoveda = nacti("pism-x86-64", "napoveda")
    pc_preklad = (Path(__file__).resolve().parent / "pism-x86-64" / "web" / "preklad.js").read_text(encoding="utf-8")
    vetrak_je = False
    for cast in pc_napoveda.texty()["casti"]:
        for veta in cast["odstavce"]:
            if "Raspberry Pi 4" in veta and "není" not in veta:
                vetrak_je = True
            if f'"{veta}"' not in pc_preklad:
                chyby.append("V počítači chybí angličtina: " + veta[:80])
    cekej(not vetrak_je, "Nápověda počítače neslibuje větrák Pi 4")
    cekej(not (Path(__file__).resolve().parent / "pism-x86-64" / "vetrak.py").exists(), "Ve složce počítače není větrák")

    if chyby:
        print("\n".join(chyby))
        return 1
    print("zkousky disků prošly")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
