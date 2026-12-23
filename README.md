The English version is below.

# PISM

**Aktuální verze 1.4, vystavená 22. 12. 2026. BETA**

PISM je nadstavba pro debian linux LITE jak verzi ARM tak verzi 64bit x86.

Chtěl jsem něco co bude snadno nastavitelné jako NAS

Sdílené složky, účty, disky a zrcadlo se ovládají v prohlížeči.

PISM je v českém a anglickém jazyce.

PISM je pod licencí GrosiStudia. Další vývoj můžeš podpořit příspěvkem na PayPal grossmann@7ruzi.cz. Hodí se třeba 200 Kč, potěší i méně. Nic se tím neodemkne.

Po instalaci nejsou sdílené složky ani připojené disky. Účet správce je admin a má výchozí heslo pismnas.

V prohlížeči se otevře adresa IP kde zařízení leží. Je to šifrované https. Za adresu se číslo portu nepíše, třeba https://192.168.1.50. Instalační věta tu adresu na konci vypíše. Při prvním otevření prohlížeč ukáže varování, že certifikát nezná.

Po přihlášení se heslo správce musí hned změnit. Nové heslo má mít aspoň 8 znaků. Dokud se heslo nezmění, do PISM se nedostaneš.

Na konci instalace se skript zeptá, jestli smí tvůrci poslat, že se PISM nainstaloval. Napíšeš yes, nebo no. Při yes se na 7ruzi.cz pošle náhodná značka stroje, aby šlo spočítat instalace. Stejný stroj se počítá jednou. Při no se nic nepošle a PISM se nainstaluje. Jméno, složky ani disky se neposílají. Server při yes vidí veřejnou adresu, ze které instalace přišla.

Na desku ARM nebo pc X86-64 se nejdřív připraví Debian LITE a zapojí se internet. Doporučujeme přihlášení přes SSH z jiného počítače. Při instalaci Debianu je proto potřeba zaškrtnout SSH. Na Raspberry Pi OS se SSH zapíná v nastavení.

Na Raspberry Pi stačí tahle věta:

```
sudo apt-get update && sudo apt-get install -y curl && curl -fsSL https://raw.githubusercontent.com/grosiln/pism/main/priprav.sh | sudo bash
```

Na čistém Debianu bez sudo se přepni na roota příkazem `su -` (i s pomlčkou) a použij:

```
apt-get update && apt-get install -y curl && curl -fsSL https://raw.githubusercontent.com/grosiln/pism/main/priprav.sh | bash
```

Žádný soubor se tam nekopíruje. Přípravný skript doinstaluje curl, certifikáty a správu sítě a pak spustí instalaci PISM.

Soubory [priprav.sh](priprav.sh) a [instaluj.sh](instaluj.sh) jsou tu k nahlédnutí.

**Přechod na verzi 1.4 BETA se udělá stejným scriptem v terminálu jako nová instalace PISM. Žlutá aktualizace na ploše tenhle přechod neudělá. Důvod je přechod na zabezpečené stažení balíku z GitHubu. Účty, složky, disky, zrcadlo i síť zůstanou. Po přechodu se stránka otevře šifrovaně. Další novější verze už zase přijdou ikonou Aktualizace PISM.**

## První spuštění

Přihlásíš se účtem admin a výchozím heslem **pismnas**. Pak se heslo musí hned změnit. Nic jiného v PISM ještě není.

## Plocha

Až je heslo změněné, otevře se plocha. Datový disk ještě není.

![Plocha prázdného PISM](obrazky/plocha.png)

## Disky

Systémová karta je jen ta, na které běží systém. Připojený disk tam není. Přidá se až později, v Diskách.

![Disky bez připojeného disku](obrazky/disky.png)

## Sdílené složky

Složka jde založit až ve chvíli, kdy je datový disk.

![Sdílené složky, dokud není disk](obrazky/slozky.png)

## Licence

PISM je poskytován zdarma pod vlastní licencí GrosiStudia License.

Software může kdokoliv zdarma stáhnout, instalovat a používat. Zdrojový kód je veřejně dostupný k nahlížení a studijním účelům.

Úpravy zdrojového kódu, vytváření odvozených verzí, forků a další distribuce softwaru nejsou bez předchozího písemného souhlasu GrosiStudia povoleny.

Plné znění licence najdete v souboru [GrosiStudia License](GrosiStudia%20License).

---

**Current version 1.4, released 22 December 2026. BETA**

PISM is an add-on for Debian Linux LITE, available for both ARM and 64-bit x86 architectures.

I wanted something that could be easily configured as a NAS.

Shared folders, user accounts, drives, and mirroring (RAID 1) are managed via a web browser.

PISM is available in Czech and English.

PISM is licensed under GrosiStudia. You can support further development via a PayPal contribution to grossmann@7ruzi.cz. A donation of around 200 CZK is appreciated, though any amount is welcome. Please note that this does not unlock any additional features.

After installation there are no shared folders or mounted drives. The administrator account is admin and the default password is pismnas.

Access the system by entering the device's IP address into your web browser. It uses encrypted HTTPS (e.g., https://192.168.1.50). You do not need to specify the port number in the URL. The installation command will display the correct address upon completion. On first open the browser shows a warning that it does not know the certificate.

After sign-in the administrator password must be changed at once. The new password needs at least 8 characters. Until the password is changed, you cannot get into PISM.

At the end of installation the script asks whether it may tell the author that PISM was installed. Type yes or no. If you type yes, a random machine mark is sent to 7ruzi.cz so installations can be counted. The same machine is counted once. If you type no, nothing is sent and PISM is installed. No name, folders or disks are sent. If you type yes, the server sees the public address the installation came from.

First, set up Debian LITE on an ARM board or an x86-64 PC and connect it to the internet. We recommend signing in over SSH from another computer. During Debian installation, SSH therefore needs to be enabled. On Raspberry Pi OS, SSH is turned on in the settings.

On Raspberry Pi this sentence is enough:

```
sudo apt-get update && sudo apt-get install -y curl && curl -fsSL https://raw.githubusercontent.com/grosiln/pism/main/priprav.sh | sudo bash
```

On a clean Debian without sudo, switch to root with `su -` (including the dash) and use:

```
apt-get update && apt-get install -y curl && curl -fsSL https://raw.githubusercontent.com/grosiln/pism/main/priprav.sh | bash
```

No files need to be copied over. The preparation script installs curl, certificates and network management, then starts the PISM installation.

The files [priprav.sh](priprav.sh) and [instaluj.sh](instaluj.sh) are here to read.

**The transition to version 1.4 BETA is done with the same script in the terminal as a new PISM installation. The yellow update on the desktop will not do this transition. The reason is the transition to a secured download of the package from GitHub. Accounts, folders, disks, the mirror and the network stay. After the transition the page opens encrypted. Later newer versions will again come with the PISM Update icon.**

## First start

You sign in with the account admin and the default password **pismnas**. Then the password must be changed at once. Nothing else is in PISM yet.

## Desktop

Once the password is changed, the desktop opens. There is no data disk yet.

![Desktop of an empty PISM](obrazky/plocha.png)

## Disks

The system card is only the one the system runs on. A connected disk is not there. It is added later, in Disks.

![Disks with no disk connected](obrazky/disky.png)

## Shared folders

A folder can be created only once there is a data disk.

![Shared folders, while there is no disk](obrazky/slozky.png)
## License

PISM is provided free of charge under the custom GrosiStudia License.

Anyone may download, install and use the software free of charge. The source code is publicly available for viewing and educational purposes.

Modifying the source code, creating derivative works or forks, and redistributing the software are not permitted without prior written permission from GrosiStudia.

The full license text is available in the [GrosiStudia License](GrosiStudia%20License) file.
