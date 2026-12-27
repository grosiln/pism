# -*- coding: utf-8 -*-
"""PISM: texty nápovědy pro ARM."""

from pathlib import Path


SOUBOR_LICENCE = "GrosiStudia License"


def _licence():
    slozka = Path(__file__).resolve().parent
    for koren in (slozka, slozka.parent):
        try:
            text = (koren / SOUBOR_LICENCE).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        nadpis = "\n# Licence GrosiStudia\n"
        anglicky, oddeleni, cesky = text.partition(nadpis)
        if not oddeleni:
            return {"cs": text, "en": text}
        original, oddeleni, poznamka = anglicky.rpartition("\n---\n")
        if not oddeleni:
            return {"cs": text, "en": text}
        return {"cs": (poznamka + nadpis + cesky).strip(), "en": original.strip()}
    return {}


def texty():
    return {"casti": [
        {
            "nazev": "Síť",
            "odstavce": [
                "Tady se nastavuje, jak je zařízení v síti. Vidíš jméno, kabel, Wi-Fi a společné nastavení.",
                "PISM se v prohlížeči otevírá šifrovaně. Při prvním otevření prohlížeč ukáže varování, že certifikát nezná. Po potvrzení stránka běží šifrovaně.",
                "Na úvodní stránce jde stáhnout certifikát. Prohlížeč ho sám do důvěryhodných nepřidá. Chrome a Edge ho berou z Windows, do důvěryhodných kořenových certifikačních autorit. Firefox má vlastní úložiště. Potom otevři stránku adresou, která v certifikátu je.",
                "Jméno zařízení se uloží a zůstane i po restartu.",
                "U kabelu i u Wi-Fi se volí adresa z routeru, nebo pevná adresa, maska a brána.",
                "Společně se volí, kudy se chodí ven, a dva DNS. Platí pro kabel i pro Wi-Fi a zůstanou po restartu.",
                "Když je kabel zapojený, ven se chodí kabelem a Wi-Fi je potlačená. Uložená síť a její heslo zůstanou. Když kabel po restartu není, Wi-Fi se sama přihlásí.",
            ],
        },
        {
            "nazev": "Disky",
            "odstavce": [
                "Karty jsou pod sebou. Systémový disk, každý datový disk a zrcadlo mají každá vlastní kartu. Pod nimi je Přidat disk a BETA RAID.",
                "Způsob připojení je jen informace. Může být USB, SATA, NVMe, SAS, SD karta, eMMC, nebo neznámé. Podle něj se disk nevyřazuje.",
                "Systémový disk je jen informace. Pozná se podle toho, že na něm běží systém, ne podle jména. Ukáže volné místo. Odebrat ani Formát u něj není a sdílená složka na něj nejde.",
                "Datový disk ukáže model, velikost, způsob připojení a volné místo. Když je datových disků víc, každý má vlastní kartu.",
                "Odebrat disk vyřadí z PISM. Složky na něm ze seznamu zmizí. V okně je zaškrtnutí Smazat data na disku. Bez zaškrtnutí data na disku zůstanou a jiný Linux je přečte přímo. Se zaškrtnutím se data smažou. Potvrzení je ODEBRAT.",
                "Formát je bokem, vedle Odebrat. Formát disk smaže a data nejdou vrátit. Disk v PISM zůstane, jen prázdný. Potvrzení je SMAZAT.",
                "PISM připojí disk bez mazání, jen když má právě jeden čitelný oddíl ext4 a na něm existující sdílené složky PISM. Čitelnost kontroluje bez zápisu.",
                "Po výměně systémové karty nová instalace najde složky i bez zálohy nastavení. Bez zálohy jim správce musí znovu nastavit práva.",
                "Disk s více oddíly nebo bez použitelné struktury PISM může být nabídnut jen k přípravě. To neznamená, že je prázdný.",
                "Naformátovat na ext4 smaže data ze všech oddílů vybraného disku. PISM vytvoří tabulku GPT a jeden oddíl ext4 přes dostupnou kapacitu disku. Formát se spustí až po napsání SMAZAT a potvrzení.",
                "PISM tímto způsobem nepřipojuje ani neformátuje systémový disk, členy RAIDu ani disky, u kterých zjistí chybu čtení.",
                "Zrcadlo má vlastní kartu. Řekne, jestli je v pořádku a oba disky jedou, jestli se zrcadlo synchronizuje, nebo že je oslabené, protože jeden disk chybí. Dokud se skládá, ukáže i rychlost a kolik hodin a minut zbývá. Každý disk ze zrcadla má vlastní SMART.",
                "Odebrat zrcadlo ho vyřadí z PISM. Zaškrtnutí Smazat data na discích je stejné jako u disku. Bez zaškrtnutí data zůstanou. Jiný Linux je přečte, když zrcadlo znovu složí. Potvrzení je ODEBRAT.",
                "Formát zrcadla je bokem. Zrcadlo smaže a data nejdou vrátit. Zrcadlo v PISM zůstane, jen prázdné. Potvrzení je SMAZAT.",
                "SMART je vedle Odebrat a Formát. Stav je Výborný, Dobrý, nebo Špatný. Když to z disku nejde přečíst, okno to řekne a stav nevymyslí.",
            ],
        },
        {
            "nazev": "Zrcadlo",
            "odstavce": [
                "Tlačítko nejdřív řekne, že jde o software RAID. Když jsou mezi disky USB, ukáže i potíže USB. Konfigurace se otevře až po větě, že to bereš na vědomí.",
                "RAID není záloha. Smazaný soubor nebo chybný zápis je na discích v poli.",
                "V konfiguraci se ukazují jen disky, které mají pár stejné kapacity. Systémový disk se nenabízí. Do zrcadla jdou jen dva disky.",
                "Zavřít bez napsání SMAZAT nic nesmaže. Zrcadlo je jen jedno. Další se nezaloží, dokud se tohle neodebere.",
                "Dokud se zrcadlo skládá, karta ukáže rychlost skládání a kolik hodin a minut zbývá. Čas je odhad a může se hýbat podle rychlosti.",
            ],
        },
        {
            "nazev": "Uživatelé",
            "odstavce": [
                "Správce spravuje celé PISM. Uživatel slouží ke složkám a službám a správu nedělá. Ikony správy nevidí.",
                "Po instalaci se přihlas jako admin výchozím heslem. Pak nastav nové heslo, nebo obnov konfiguraci ze zálohy.",
                "Při první změně výchozího hesla musí nové heslo mít aspoň 8 znaků, 1 velké písmeno, 4 číslice a 1 povolený speciální znak. Povolené znaky ukáže stránka při změně hesla.",
                "Při zakládání a při změně hesla jde znaky ukázat a zase schovat.",
                "Přidat založí účet a zvolí, jestli je správce, nebo uživatel.",
                "Nové heslo má mít aspoň 8 znaků. Po 8 špatných přihlášeních se ten účet i ta adresa na 15 minut zastaví.",
                "Heslo nesmí obsahovat konec řádku. Účet, který už v systému je a nepatří PISM, založit nejde.",
                "Upravit mění typ účtu, stav a heslo. Heslo se změní, jen když se vyplní. Prázdné pole heslo nechá.",
                "Při zakládání nebo úpravě účtu Zavřít zahodí neuložené změny. Změny uloží jen Potvrdit a uložit.",
                "Po změně hesla se účet na ostatních zařízeních odhlásí.",
                "Účet jde vypnout. Vypnutý účet zůstane v seznamu. Složky a práva zůstanou. Do PISM, do sdílení ani do FTP se nedostane. Znovu ho zapne jen správce.",
                "Posledního zapnutého správce nejde změnit na uživatele, vypnout ani smazat.",
                "Smazání účtu účet odebere. Složky zůstanou.",
            ],
        },
        {
            "nazev": "Sdílené složky",
            "odstavce": [
                "Složka leží na datovém disku, nebo na připojeném zrcadle. Když je takových míst víc, při zakládání nové složky se vybere, kam přijde. Když je místo jen jedno, výběr se neukáže. Dosavadní složka zůstane, kde je. Bez disku ji založit nejde.",
                "Složka se jménem global založit nejde.",
                "Když se disk nebo zrcadlo připojí a na něm už sdílené složky jsou, PISM je sám přidá. Bere jen složky, které se sdílejí. Když k nim v konfiguraci zůstanou práva, nastaví je. Když konfigurace není, složky jen přidá a práva nastaví správce.",
                "U jednoho účtu se zvlášť volí přístup ke sdílené složce a zvlášť k FTP. U obojího je nemá přístup, pouze čtení, nebo plný přístup.",
                "Změny práv uloží jen Potvrdit a uložit. Zavřít i Escape neuložené změny zahodí.",
                "Kdo má právo jen ke složce, do FTP se nedostane. Kdo má právo jen k FTP, složku v síti nevidí.",
                "Smazat složku nejdřív upozorní, že zmizí všechna data uvnitř. Smaže je až druhé tlačítko. Složku nejde vrátit.",
            ],
        },
        {
            "nazev": "Služby",
            "odstavce": [
                "SSH, Samba a FTPS jdou zapnout a vypnout. Po potvrzení se to uloží hned a zůstane po restartu.",
                "SSH je přihlášení na zařízení. Je jen zapnuté, nebo vypnuté.",
                "Účty z PISM se přes SSH nepřihlásí.",
                "Samba pouští účty z PISM jen do složek, ke kterým mají právo ke složce. Když je Samba vypnutá, složky v síti nejsou. FTPS může běžet dál.",
                "FTPS pouští účty z PISM jen do složek, ke kterým mají právo k FTP. Kdo nemá právo k FTP u žádné složky, se nepřihlásí. Bez hesla se nikdo nedostane.",
                "FTPS je šifrované FTP. Program musí umět FTPS. Při prvním připojení ukáže varování, že certifikát nezná.",
                "Pro zapnutí FTPS stačí připojený datový disk nebo zrcadlo. Potvrdit a uložit změnu použije; Zavřít ji zahodí.",
                "Když je FTPS vypnuté, nepřipojí se nikdo, i když má u složky právo k FTP.",
            ],
        },
        {
            "nazev": "Datum a čas",
            "odstavce": [
                "Ukazuje, kolik je hodin, jaké je pásmo a jestli čas bere server, nebo je nastavený ručně.",
                "Odkud čas se volí buď ze serveru, nebo ručně. Obojí najednou nejde. Když čas bere server, ruční čas se nepoužije. Když se nastaví ručně, server se vypne, aby hodiny hned zase nepřepsal.",
                "Časové pásmo je seznam pásem. Předvolené je to, které zařízení právě používá.",
            ],
        },
        {
            "nazev": "Větrák",
            "odstavce": [
                "Ikona Větrák je na ploše jen na Raspberry Pi 4. Tady si sám nastavíš, jak bude PISM větrák ovládat.",
                "Pin je číslo na liště. Zadej pin, na kterém je zapojené ovládání větráku.",
                "Ručně nastavíš otáčky po 10 %. Větrák pak jede pořád stejně, bez ohledu na teplotu.",
                "Podle křivky jede větrák podle teploty. U každého stupně nastavíš teplotu a otáčky po 10 %. Při chladnutí otáčky klesnou o pět stupňů níž.",
                "Uložené nastavení zůstane i po restartu.",
            ],
        },
        {
            "nazev": "Záloha konfigurace",
            "odstavce": [
                "V Informacích o systému zvol Stáhnout zálohu. Nastav heslo k záloze a soubor .pism si ulož do počítače. Heslo si ulož zvlášť; bez něj zálohu neobnovíš.",
                "Záloha obsahuje účty a přihlašovací údaje k webu, Sambě i FTPS, evidenci složek a práv, mapování disků a zrcadla, síť, čas, služby, certifikát, jazyk a nastavení větráku, pokud je dostupný. Neobsahuje uživatelská data ani operační systém.",
                "Konfiguraci obnovíš v Informacích o systému nebo po prvním přihlášení výchozím heslem. Vyber soubor z počítače a zadej heslo k záloze. PISM soubor zkontroluje před změnami.",
                "Po obnově se přihlas původním účtem a heslem a restartuj zařízení. Po restartu může mít původní adresu, jméno a certifikát. Připoj původní disky před restartem; bez nich jejich sdílení nebude dostupné.",
            ],
        },
        {
            "nazev": "Informace o systému",
            "odstavce": [
                "Je tu jméno, verze PISM, zařízení, systém, jádro, Python, čas, jak dlouho běží, teplota, paměť a větrák. V liště je značka stroje, číslo verze a bíle datum, kdy verze vyšla.",
                "Větrák se nastavuje pod ikonou Větrák. Na jiném zařízení tahle větev napíše, že není dostupné, a službu větráku nezapne.",
                "Na ploše vpravo pod žlutou čárou je rychlý pohled. Je tam název v síti, adresa, jestli jde ven kabel nebo Wi-Fi, přenos, jak dlouho zařízení běží a teplota procesoru. Pak volné místo a SMART. U zrcadla je i jeho stav, tedy i synchronizace a kolik procent už je hotovo. Dokud se zrcadlo skládá, ukáže i rychlost a zbývající čas a pohled se sám obnovuje. Vidí to i uživatel, který správu nedělá.",
            ],
        },
        {
            "nazev": "Napájení",
            "odstavce": [
                "Jméno přihlášeného není tlačítko. Vedle něj je ikona napájení.",
                "Kliknutí rozbalí Odhlásit, Restartovat a Vypnout. Kdo správu nedělá, vidí jen Odhlásit.",
                "Restart zařízení na chvíli odpojí a pak zase naběhne. Vypnutí ho nechá stát, dokud ho nezapneš. Nic se nemaže.",
            ],
        },
        {
            "nazev": "Zavírání",
            "odstavce": [
                "Když okno jen otevřeš, nic nezměníš a dáš Zavřít, zavře se hned. Nic se neukládá.",
                "Při zakládání nebo úpravě účtu Zavřít zahodí neuložené změny. Změny uloží jen Potvrdit a uložit.",
                "V ostatních oknech, která ukládají při zavření, po změně hodnoty a kliknutí na Zavřít naskočí ukládání. Pak se předchozí stránka znovu načte.",
                "Samotné Zavřít nespustí žádnou akci s diskem ani nesmaže složku. Volba Připojit bez mazání zachová data na disku a nevyžaduje napsat SMAZAT. Odebrání disku potvrď slovem ODEBRAT. Při formátování disku nebo zrcadla a při založení zrcadla napiš SMAZAT.",
            ],
        },
        {
            "nazev": "Aktualizace PISM",
            "odstavce": [
                "PISM se samo podívá, jestli je novější verze. Podívá se, když správce otevře plochu, a znovu nejdřív za den.",
                "Když novější verze je, na ploše přibude ikona Aktualizace PISM. Když není, ikona tam není.",
                "Aktualizovat vymění program. Účty, složky, disky, zrcadlo i síť zůstanou. Větrák se znovu zapne jen na Raspberry Pi 4. Když se nová verze nespustí, zůstane běžet ta současná.",
                "PISM přijme jen aktualizaci s naším podpisem.",
            ],
        },
        {
            "nazev": "GrosiStudio",
            "odstavce": [
                "Ikona je na ploše správce, za Nápovědou a před Darovat.",
                "Kliknutí otevře v prohlížeči nové okno na https://7ruzi.cz/grosistudio. PISM zůstane otevřené.",
                "Běžný účet ikonu nevidí.",
            ],
        },
        {
            "nazev": "Darovat",
            "odstavce": [
                "PISM jede naplno. Víc disků i zrcadlo jdou používat včetně zápisu. Nic se za dar nezamyká a nic se neodemkne.",
                "Tlačítko Darovat je na ploše správce. Otevře poděkování a PayPal grossmann@7ruzi.cz. Mail je v okně tučně. Hodí se třeba 200 Kč, ale potěší i méně.",
                "Běžný účet tlačítko ani okno nevidí.",
            ],
        },
        {
            "nazev": "Licence",
            "odstavce": [],
            "licence": _licence(),
        },
    ]}
