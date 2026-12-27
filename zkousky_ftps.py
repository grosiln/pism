"""Místní zkoušky FTPS bez instalace služby, změn účtů a skutečného připojování."""

import os
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


vetev = sys.argv.pop(1) if len(sys.argv) > 1 and sys.argv[1] in ("pism", "pism-x86-64") else "pism"
sys.path.insert(0, str(Path(__file__).resolve().parent / vetev))
import stroj
import sdileni


class TestFTPS(unittest.TestCase):
    def setUp(self):
        zasobnik = self.enterContext(ExitStack())
        self.patch = lambda *args, **kw: zasobnik.enter_context(patch.object(*args, **kw))
        p = Path(zasobnik.enter_context(TemporaryDirectory()))
        self.koren = p / "nove-ftps"
        self.puvodni = p / "hlavni" / "ftp"
        self.puvodni.mkdir(parents=True)
        (self.puvodni / "poznamka.txt").write_text("nesmazat")
        self.seznam = p / "vsftpd.userlist"
        self.fstab = p / "fstab"
        self.fstab.write_text(f"system / ext4 defaults 0 1\nstare {self.puvodni}/admin/data none bind 0 0 # pism-ftp\n")
        self.patch(sdileni, "FTP_KOREN", self.koren)
        self.patch(sdileni, "FTP_PUVODNI_KOREN", self.puvodni)
        self.patch(sdileni, "FTP_UZIVATELE", p / "users")
        self.patch(sdileni, "FTP_SEZNAM", self.seznam)
        self.patch(stroj, "MISTO", p / "hlavni")
        self.patch(stroj, "FSTAB", self.fstab)
        self.patch(stroj, "mista_pro_slozky", return_value=[
            {"klic": "disk-uuid", "misto": str(p / "disk")},
            {"klic": "zrcadlo", "misto": str(p / "raid")},
        ])
        self.patch(stroj, "_aktivni_ucty", return_value=["admin", "bezprava"])
        self.patch(stroj, "_jednotka_bezi", return_value=True)
        self.patch(stroj, "_jednotka_zapnuta", return_value=True)
        self.patch(sdileni, "_ftp_pripraveno", return_value=True)
        self.patch(sdileni, "_odpoj_ftp_ted")
        self.patch(sdileni, "_mounty_ftp", return_value=[])
        self.patch(os, "chown", create=True)
        self.beh = self.patch(stroj, "_beh")
        self.cteni = p / "disk" / "slozky" / "cteni"
        self.zapis = p / "raid" / "slozky" / "zapis"
        for cesta in (self.cteni, self.zapis):
            cesta.mkdir(parents=True)
        self.patch(sdileni, "_nacti_slozky", return_value={
            "cteni": {"disk": "disk-uuid", "prava": {"admin": {"ftp": "cteni"}, "neaktivni": {"ftp": "zapis"}}},
            "zapis": {"disk": "zrcadlo", "prava": {"admin": {"ftp": "zapis"}, "bezprava": {"slozka": "zapis"}}},
            "chybi": {"disk": "nepritomen", "prava": {"admin": {"ftp": "zapis"}}},
        })

    def test_datovy_disk_a_zrcadlo_bez_hlavniho_svazku(self):
        self.assertFalse(stroj.MISTO.is_mount())
        sdileni._obnov_ftp()
        prikazy = [volani.args[0] for volani in self.beh.call_args_list]
        self.assertEqual(prikazy[0], ["systemctl", "stop", "vsftpd"])
        self.assertEqual(prikazy[-1], ["systemctl", "start", "vsftpd"])
        self.assertIn(["mount", "--bind", str(self.cteni.resolve()), str(self.koren / "admin" / "cteni")], prikazy)
        self.assertIn(["mount", "-o", "remount,bind,ro", str(self.koren / "admin" / "cteni")], prikazy)
        self.assertIn(["mount", "--bind", str(self.zapis.resolve()), str(self.koren / "admin" / "zapis")], prikazy)
        self.assertNotIn(["mount", "-o", "remount,bind,ro", str(self.koren / "admin" / "zapis")], prikazy)
        self.assertEqual(self.seznam.read_text(), "admin\n")
        self.assertEqual({c.name for c in (self.koren / "admin").iterdir()}, {"cteni", "zapis"})
        fstab = self.fstab.read_text()
        self.assertIn("system / ext4", fstab)
        self.assertNotIn(str(self.puvodni), fstab)
        self.assertIn(f"bind,ro,nofail,x-systemd.requires-mounts-for={self.cteni.resolve().parent.parent}", fstab)
        self.assertEqual((self.puvodni / "poznamka.txt").read_text(), "nesmazat")

    def test_zapnuti_vyzaduje_disk_nebo_zrcadlo(self):
        self.patch(stroj, "_balicek", side_effect=RuntimeError("příprava služby"))
        for zdroj in stroj.mista_pro_slozky():
            stroj.mista_pro_slozky.return_value = [zdroj]
            with self.assertRaisesRegex(RuntimeError, "příprava služby"):
                sdileni._priprav_ftp()
        stroj.mista_pro_slozky.return_value = []
        with self.assertRaisesRegex(stroj.StrojChyba, "připoj datový disk nebo zrcadlo"):
            sdileni._priprav_ftp()

    def test_po_chybe_pripojeni_se_pristupy_neotevrou_a_lze_opakovat(self):
        self.seznam.write_text("stary-ucet\n")

        def chyba(prikaz):
            if prikaz[:2] == ["mount", "-o"]:
                raise stroj.StrojChyba("Nepodařilo se nastavit čtení.")

        self.beh.side_effect = chyba
        with self.assertRaises(stroj.StrojChyba):
            sdileni._obnov_ftp()
        self.assertEqual(self.seznam.read_text(), "")
        self.assertNotIn("# pism-ftp", self.fstab.read_text())
        self.assertFalse(any(v.args[0] == ["systemctl", "start", "vsftpd"] for v in self.beh.call_args_list))
        self.beh.side_effect = None
        stroj._jednotka_bezi.return_value = False
        sdileni._obnov_ftp()
        self.assertEqual(self.seznam.read_text(), "admin\n")
        self.beh.assert_called_with(["systemctl", "start", "vsftpd"])


if __name__ == "__main__":
    unittest.main()
