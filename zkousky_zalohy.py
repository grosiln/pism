"""Místní zkoušky exportu a obnovy. Příkazy Linuxu jsou nahrazené simulací."""

import http.client
import json
import sys
import threading
import types
import unittest
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

v = sys.argv.pop(1) if len(sys.argv) > 1 and sys.argv[1] in ("pism", "pism-x86-64") else "pism"
sys.path.insert(0, str(Path(__file__).resolve().parent / v))
try:
    import pwd
except ImportError:
    sys.modules["pwd"] = types.ModuleType("pwd")

import server
import zaloha

stroj = zaloha.stroj
HESLO = "Záloha-test-1234"
PUVODNI = "Origin-8765!"
UUID = "10101010-1010-1010-1010-101010101010"


def zaznam(heslo, typ="spravce", zmena=False):
    return {"typ": typ, "aktivni": True, "zmenit_heslo": zmena,
            "sul": "zkusebni_sul", "heslo": server._hash_heslo(heslo, "zkusebni_sul")}


class TestZalohy(unittest.TestCase):
    def setUp(self):
        zasobnik = self.enterContext(ExitStack())
        self.patch = lambda modul, jmeno, *args, **kw: zasobnik.enter_context(patch.object(modul, jmeno, *args, **kw))
        p = Path(zasobnik.enter_context(TemporaryDirectory()))
        self.p, self.ucty = p, p / "uzivatele.json"
        for jmeno, hodnota in {
            "DATA": p, "SOUBOR_SLOZEK": p / "slozky.json", "SOUBOR_VETRAKU": p / "vetrak.json",
            "SOUBOR_MIMO": p / "mimo.json", "FSTAB": p / "fstab", "HOSTS": p / "hosts",
            "MISTO": p / "hlavni", "DALSI_KOREN": p / "dalsi"
        }.items():
            self.patch(stroj, jmeno, hodnota)
        self.patch(zaloha, "HOSTNAME", p / "hostname")
        self.patch(zaloha, "STAV_OBNOVY", p / "stav-obnovy.json")
        self.patch(zaloha, "SLOZKA_WIFI", p / "wifi")
        self.patch(zaloha.sit, "PAMET_WIFI", p / "wifi-pripojeni")
        self.patch(zaloha.raid, "MDADM", p / "mdadm.conf")
        self.patch(zaloha.cas, "NASTAVENI", p / "cas.conf")
        self.patch(server, "DATA", p)
        self.patch(server, "USERS", self.ucty)
        self.patch(server, "_obnova_ceka", False)
        self.patch(server, "_sessions", {})
        self.patch(server, "_neuspechy", {})
        self.patch(server, "_zapis")
        (p / "hosts").write_text("127.0.0.1 localhost\n127.0.1.1 nyni\n", encoding="utf-8")
        (p / "fstab").write_text("UUID=system / ext4 defaults 0 1\n", encoding="utf-8")
        (p / "hostname").write_text("nyni\n", encoding="utf-8")
        self.patch(stroj, "_blokova", return_value=[])
        self.patch(stroj, "_jednotka_zapnuta", return_value=False)
        self.patch(stroj, "_jednotka_bezi", return_value=False)
        self.patch(stroj, "nastav_sluzbu")
        self.patch(stroj, "_samba")
        self.patch(stroj, "_prepni_jednotku")
        self.patch(stroj, "zajisti_ssh_zakaz")
        self.patch(stroj, "zajisti_ucet")
        self.patch(stroj, "_skupina")
        self.patch(zaloha.cas, "_pasma_seznam", return_value=["Europe/Prague"])
        self.patch(zaloha.cas, "nastav_pasmo")
        self.patch(zaloha.cas, "nastav_zdroj")
        self.patch(zaloha, "_lan_profil", return_value="")
        self.patch(zaloha, "_spusteni", return_value="pred")
        self.data = {
            "ucty": {"admin": zaznam(PUVODNI), "dalsi": zaznam(PUVODNI, "uzivatel")},
            "pristup": {"admin": {"linux": "$6$test$otisk", "samba": "A" * 32},
                        "dalsi": {"linux": "$y$j9T$test$otisk", "samba": "B" * 32}},
            "slozky": {"data": {"disk": UUID, "prava": {"dalsi": {"slozka": "cteni", "ftp": "zapis"}}}},
            "disky": [{"uuid": UUID, "misto": str(stroj.DALSI_KOREN / UUID), "druh": "pism-dalsi-pripojeny"}],
            "raid": "", "mimo": [], "vetrak": None, "certifikat": None, "jazyk": "en",
            "sit": {"jmeno": "puvodni-pism", "lan": {"ipv4.method": "manual", "ipv4.addresses": "192.168.9.4/24"},
                    "wifi": {"pism-test": {"ssid": "Wi-Fi; test", "sprava": "wpa-psk", "heslo": " test\\heslo ",
                                           "ipv4": {"ipv4.method": "auto"}}}, "posledni": "pism-test"},
            "cas": {"pasmo": "Europe/Prague", "ntp": True, "server": "ntp.example.org"},
            "sluzby": {"ssh": False, "samba": True, "ftp": False},
        }
        self.linux = {"admin": "$6$aktualni$otisk"}
        self.samba = {"admin": "C" * 32}
        self.zmeny = []
        self.patch(stroj, "_linux_uid", side_effect=lambda u: 1001 if u in self.linux else None)
        self.patch(stroj, "_cizi_linux_ucet", return_value=False)
        self.patch(zaloha, "_linux_heslo", side_effect=self.linux.__getitem__)
        self.patch(zaloha, "_samba_ucty", side_effect=lambda: dict(self.samba))
        self.patch(zaloha, "_nastav_linux", side_effect=self.linux.update)
        self.patch(zaloha, "_nastav_sambu", side_effect=lambda u, a: self.samba.update(u))
        self.patch(stroj, "_beh", side_effect=self.prikaz)
        self.ucty.write_bytes(zaloha._json_bajty({"admin": zaznam(server.VYCHOZI_HESLO, zmena=True)}))

    def prikaz(self, args, **kw):
        self.zmeny.append(args)
        if args[0] == "useradd":
            self.linux[args[-1]] = "!"
        elif args[0] == "pdbedit":
            self.samba.pop(args[-1])
        elif args[0] == "userdel":
            self.linux.pop(args[-1])
        else:
            assert args[0] == "systemctl", args

    def test_export_import_a_restart_bez_disku(self):
        for jmeno, hodnota in self.data["ucty"].items():
            self.linux[jmeno] = self.data["pristup"][jmeno]["linux"]
            self.samba[jmeno] = self.data["pristup"][jmeno]["samba"]
        self.ucty.write_bytes(zaloha._json_bajty(self.data["ucty"]))
        stroj.SOUBOR_SLOZEK.write_bytes(zaloha._json_bajty(self.data["slozky"]))
        stroj.FSTAB.write_text("\n".join(zaloha._radky_disku(self.data["disky"])) + "\n", encoding="utf-8")
        self.data["vetrak"] = stroj._vychozi_vetrak()
        self.data["vetrak"]["rezim"] = "rucne"
        self.data["sluzby"]["ftp"] = True
        stroj.SOUBOR_VETRAKU.write_bytes(zaloha._json_bajty(self.data["vetrak"]))
        self.patch(zaloha, "_sber_site", return_value=self.data["sit"])
        self.patch(zaloha.cas, "stav", return_value=self.data["cas"])
        self.patch(zaloha.cas, "_adresa_ze_souboru", return_value=self.data["cas"]["server"])
        self.patch(stroj, "sluzby", return_value={"polozky": [
            {"id": k, "zapnuto": z} for k, z in self.data["sluzby"].items()
        ]})
        soubor = zaloha.exportuj(HESLO, "en")["soubor"]
        self.assertNotIn("ntp.example.org", soubor)
        self.assertEqual(zaloha._rozbal(soubor, HESLO), self.data)
        self.assertNotEqual(soubor, zaloha.exportuj(HESLO, "en")["soubor"])
        stroj.SOUBOR_VETRAKU.unlink()
        zaloha.obnov(soubor, HESLO)
        self.assertTrue(zaloha.ceka_na_restart())
        self.assertIn({"teplota": 60, "procent": 75}, stroj._nacti_vetrak()["krivka"])
        self.assertEqual(stroj._nacti_vetrak(), self.data["vetrak"])
        self.assertIn("manual", (zaloha.SLOZKA_WIFI / "pism_obnova_lan.nmconnection").read_text())
        self.assertIn("pism-test", zaloha.sit.PAMET_WIFI.read_text())
        self.assertTrue(zaloha.STAV_OBNOVY.exists())
        self.assertEqual(self.linux["dalsi"], self.data["pristup"]["dalsi"]["linux"])
        self.assertEqual(self.samba["dalsi"], self.data["pristup"]["dalsi"]["samba"])
        zaloha.dokoncit_obnovu()
        stroj.nastav_sluzbu.assert_not_called()
        self.patch(zaloha, "_spusteni", return_value="po")
        self.patch(stroj, "mista_pro_slozky", return_value=[])
        zaloha.dokoncit_obnovu()
        self.assertTrue(zaloha.STAV_OBNOVY.exists())
        self.assertEqual(zaloha._json(zaloha.STAV_OBNOVY)["pripojeno"], [])
        stroj.nastav_sluzbu.assert_called_once_with("samba", True)
        stroj.nastav_sluzbu.reset_mock()
        self.patch(stroj, "mista_pro_slozky", return_value=[{"klic": UUID}])
        zaloha.dokoncit_obnovu()
        stroj.nastav_sluzbu.assert_called_once_with("ftp", True)
        self.assertFalse(zaloha.STAV_OBNOVY.exists())

    def test_neplatne_vstupy_a_navrat_zmen(self):
        soubor = zaloha._zabal(self.data, HESLO)
        pred = self.ucty.read_bytes()
        with self.assertRaisesRegex(stroj.StrojChyba, "není správné"):
            zaloha.obnov(soubor, "špatné")
        with self.assertRaisesRegex(stroj.StrojChyba, "není správné"):
            zaloha.obnov("{}", HESLO)
        self.assertEqual(self.zmeny, [])
        self.assertEqual(self.ucty.read_bytes(), pred)
        uloz = zaloha._uloz
        selhani = [True]

        def jednou_selze(cesta, *args):
            if cesta == zaloha.HOSTNAME and selhani.pop(0):
                selhani.append(False)
                raise OSError("zkušební chyba")
            return uloz(cesta, *args)

        self.patch(zaloha, "_uloz", side_effect=jednou_selze)
        with self.assertRaisesRegex(stroj.StrojChyba, "Původní nastavení bylo vráceno"):
            zaloha.obnov(soubor, HESLO)
        self.assertEqual(self.ucty.read_bytes(), pred)
        self.assertEqual(self.linux, {"admin": "$6$aktualni$otisk"})
        self.assertEqual(self.samba, {"admin": "C" * 32})
        self.assertNotIn(UUID, stroj.FSTAB.read_text())
        self.assertFalse(zaloha.STAV_OBNOVY.exists())

    def test_http_prvni_prihlaseni(self):
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)

        def post(cesta, data, cookie=""):
            h = http.client.HTTPConnection(*httpd.server_address, timeout=15)
            try:
                h.request("POST", cesta, json.dumps(data), {"Content-Type": "application/json", "Cookie": cookie})
                odp = h.getresponse()
                obsah = json.loads(odp.read())
                hlavicka = (odp.getheader("Set-Cookie") or "").split(";")[0]
                return odp.status, obsah, hlavicka
            finally:
                h.close()

        soubor = zaloha._zabal(self.data, HESLO)
        vstup = {"soubor": soubor, "heslo": HESLO, "potvrzeno": True}
        self.assertEqual(post("/api/zaloha/obnovit", vstup)[0], 401)
        login = {"ucet": "admin", "heslo": server.VYCHOZI_HESLO}
        prihlaseni = post("/api/prihlaseni", login)
        self.assertEqual(prihlaseni[0], 200, prihlaseni)
        cookie = prihlaseni[2]
        self.assertEqual(post("/api/zaloha/stahnout", {"heslo": HESLO}, cookie)[0], 403)
        self.assertEqual(post("/api/zaloha/obnovit", {**vstup, "potvrzeno": False}, cookie)[0], 400)
        self.assertEqual(post("/api/zaloha/obnovit", {**vstup, "heslo": "špatné"}, cookie)[0], 400)
        stav, odpoved, vymazana = post("/api/zaloha/obnovit", vstup, cookie)
        self.assertEqual(stav, 200, odpoved)
        self.assertTrue(odpoved["restart"])
        self.assertNotEqual(cookie, vymazana)
        self.assertFalse(server._sessions)
        self.assertNotEqual(post("/api/prihlaseni", login)[0], 200)
        puvodni = post("/api/prihlaseni", {"ucet": "admin", "heslo": PUVODNI})
        self.assertEqual(puvodni[0], 200)
        obyc = post("/api/prihlaseni", {"ucet": "dalsi", "heslo": PUVODNI})
        self.assertEqual(obyc[0], 200)
        self.assertEqual(post("/api/zaloha/obnovit", vstup, obyc[2])[0], 403)

        self.patch(server, "_obnova_ceka", False)
        self.patch(server, "stroj", server.pomoc.obal("stroj", stroj))
        self.patch(server, "zaloha", server.pomoc.obal("zaloha", zaloha))
        stav, odpoved, _ = post("/api/zaloha/stahnout", {"heslo": "kratke"}, puvodni[2])
        self.assertEqual(stav, 400)
        self.assertEqual(odpoved["hlaseni"], "Heslo k záloze musí mít alespoň 12 znaků.")

    def test_http_chyby_maji_stav_a_hlaseni(self):
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        self.ucty.write_bytes(zaloha._json_bajty({"admin": zaznam(PUVODNI)}))

        def pozadavek(metoda, cesta, data=None, cookie=""):
            h = http.client.HTTPConnection(*httpd.server_address, timeout=15)
            try:
                h.request(metoda, cesta, data, {"Content-Type": "application/json", "Cookie": cookie})
                odp = h.getresponse()
                self.assertTrue(odp.getheader("Content-Type").startswith("application/json"))
                return odp.status, json.loads(odp.read()), (odp.getheader("Set-Cookie") or "").split(";")[0]
            finally:
                h.close()

        self.assertEqual(pozadavek("GET", "/api/napoveda")[:2],
                         (401, {"ok": False, "hlaseni": "Nejsi přihlášen."}))
        self.assertEqual(pozadavek("POST", "/api/heslo", "{")[:2],
                         (400, {"ok": False, "hlaseni": "Požadavek se nepovedl."}))
        stav, _, cookie = pozadavek("POST", "/api/prihlaseni", json.dumps({"ucet": "admin", "heslo": PUVODNI}))
        self.assertEqual(stav, 200)
        for metoda in ("GET", "POST"):
            self.assertEqual(pozadavek(metoda, "/api/neznama", cookie=cookie)[:2],
                             (404, {"ok": False, "hlaseni": "Tato funkce PISM není dostupná."}))

        self.patch(server, "_udaje_stroje", side_effect=RuntimeError("zkusebni-vnitrni-detail"))
        with self.assertLogs(level="ERROR") as log:
            self.assertEqual(pozadavek("GET", "/api/stav")[:2], (500, {
                "ok": False, "hlaseni": "PISM narazilo na chybu při zpracování požadavku."
            }))
        self.assertIn("zkusebni-vnitrni-detail", log.output[0])


if __name__ == "__main__":
    unittest.main()
