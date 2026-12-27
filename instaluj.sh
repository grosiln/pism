#!/bin/bash
# Jeden instalacni krok. Pozna stroj a vezme spravnou slozku.
set -euo pipefail

# Po "su" bez pomlcky v PATH chybi sbin a s nim groupadd, useradd a dalsi.
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin${PATH:+:$PATH}"

hlaska() {
  printf '%s\n%s\n' "$1" "$2"
}

zastav_kartu() {
  hlaska "Kartu se nepodařilo roztáhnout na plnou kapacitu. Instalace se zastavila. PISM se nenainstalovalo." "The card could not be expanded to its full capacity. The installation stopped. PISM was not installed."
  exit 1
}

roztahni_kartu() {
  case "$MODEL" in
    *"Raspberry Pi"*) ;;
    *) return 0 ;;
  esac

  if ! command -v findmnt >/dev/null 2>&1 || ! command -v lsblk >/dev/null 2>&1 || ! command -v sfdisk >/dev/null 2>&1 || ! command -v resize2fs >/dev/null 2>&1; then
    zastav_kartu
  fi

  local zdroj disk jmeno cislo velikost typ posledni
  local disk_bajty start sektory konec volne
  zdroj="$(findmnt -n -o SOURCE / || true)"
  zdroj="$(readlink -f "$zdroj" 2>/dev/null || true)"
  case "$zdroj" in
    /dev/mmcblk*p[0-9]*) ;;
    *)
      hlaska "Systém neběží z karty. Karta se nerozšiřuje." "The system is not running from the card. The card is not expanded."
      return 0
      ;;
  esac

  jmeno="$(basename "$zdroj")"
  disk="/dev/$(lsblk -n -o PKNAME "$zdroj")"
  cislo="$(cat "/sys/class/block/$jmeno/partition")"
  velikost="$(lsblk -dn -o SIZE "$disk" | tr -d ' ')"
  hlaska "Systémová karta má $velikost." "The system card is $velikost."

  typ="$(findmnt -n -o FSTYPE / || true)"
  if [ "$typ" != "ext4" ]; then
    zastav_kartu
  fi

  posledni="$(lsblk -ln -o NAME,TYPE "$disk" | awk '$2 == "part" { jmeno = $1 } END { print jmeno }')"
  if [ "$posledni" != "$jmeno" ]; then
    zastav_kartu
  fi

  disk_bajty="$(lsblk -bdn -o SIZE "$disk")"
  start="$(cat "/sys/class/block/$jmeno/start")"
  sektory="$(cat "/sys/class/block/$jmeno/size")"
  konec=$((start + sektory))
  volne=$((disk_bajty / 512 - konec))
  if [ "$volne" -lt 65536 ]; then
    hlaska "Karta už má plnou kapacitu." "The card already has its full capacity."
    return 0
  fi

  hlaska "Rozšiřuji kartu na plnou kapacitu." "Expanding the card to its full capacity."
  if ! printf ', +\n' | sfdisk --force --no-reread -N "$cislo" "$disk" >/dev/null; then
    zastav_kartu
  fi
  partx -u "$disk" >/dev/null 2>&1 || blockdev --rereadpt "$disk" >/dev/null 2>&1 || true
  if command -v udevadm >/dev/null 2>&1; then
    udevadm settle >/dev/null 2>&1 || true
  fi

  sektory="$(cat "/sys/class/block/$jmeno/size")"
  konec=$((start + sektory))
  volne=$((disk_bajty / 512 - konec))
  if [ "$volne" -ge 65536 ]; then
    zastav_kartu
  fi
  if ! resize2fs "$zdroj" >/dev/null; then
    zastav_kartu
  fi
  hlaska "Karta je roztažená na plnou kapacitu." "The card is expanded to its full capacity."
}

if [ "$(id -u)" -ne 0 ]; then
  hlaska "Spusť tu větu znovu se sudo na začátku." "Run that sentence again with sudo at the beginning."
  exit 1
fi

hlaska "Kontroluji stroj." "Checking the computer."

if [ ! -r /etc/os-release ]; then
  hlaska "Tohle není podporovaný Debian. Instalace se zastavila. Nic se nemění." "This is not a supported Debian. The installation stopped. Nothing was changed."
  exit 1
fi
# shellcheck disable=SC1091
. /etc/os-release
case "${ID:-}" in
  debian|raspbian) ;;
  *)
    hlaska "Tohle není podporovaný Debian. Instalace se zastavila. Nic se nemění." "This is not a supported Debian. The installation stopped. Nothing was changed."
    exit 1
    ;;
esac

if ! command -v systemctl >/dev/null 2>&1 || ! command -v dpkg >/dev/null 2>&1; then
  hlaska "Chybí systemd nebo dpkg. Instalace se zastavila. Nic se nemění." "systemd or dpkg is missing. The installation stopped. Nothing was changed."
  exit 1
fi

ARCH="$(dpkg --print-architecture)"
VETEV=""
case "$ARCH" in
  arm64) VETEV="pism" ;;
  amd64) VETEV="pism-x86-64" ;;
  *)
    hlaska "Tohle není 64 bit. Instalace se zastavila. Nic se nemění." "This is not 64-bit. The installation stopped. Nothing was changed."
    exit 1
    ;;
esac

MODEL=""
if [ -r /proc/device-tree/model ]; then
  MODEL="$(tr -d '\0' < /proc/device-tree/model || true)"
fi

VETRAK=0
if [ "$VETEV" = "pism" ] && printf '%s' "$MODEL" | grep -q "Raspberry Pi 4"; then
  VETRAK=1
  hlaska "Tohle je Raspberry Pi 4, 64bitové ARM. Připravím PISM pro ARM, včetně větráku." "This is a Raspberry Pi 4, 64-bit ARM. PISM for ARM will be prepared, including the fan."
elif [ "$VETEV" = "pism" ] && printf '%s' "$MODEL" | grep -q "Raspberry Pi 5"; then
  hlaska "Tohle je Raspberry Pi 5, 64bitové ARM. Připravím PISM pro ARM. Větrák se nezapne." "This is a Raspberry Pi 5, 64-bit ARM. PISM for ARM will be prepared. The fan will not start."
elif [ "$VETEV" = "pism" ]; then
  hlaska "Tohle je 64bitové ARM. Připravím PISM pro ARM. Větrák se nezapne." "This is 64-bit ARM. PISM for ARM will be prepared. The fan will not start."
else
  hlaska "Tohle je běžný 64bitový počítač. Připravím PISM pro x86-64." "This is an ordinary 64-bit computer. PISM for x86-64 will be prepared."
fi

roztahni_kartu

hlaska "Instaluji potřebné balíčky. Je potřeba internet." "Installing the needed packages. Internet is required."
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3 python3-cryptography samba smartmontools mdadm curl ca-certificates tar openssl

if [ "$VETRAK" = "1" ]; then
  if ! apt-get install -y python3-rpi.gpio; then
    VETRAK=0
    hlaska "Větrák se nezapne, balíček pro něj chybí. PISM se instaluje dál." "The fan will not start, its package is missing. PISM installation continues."
  fi
fi

if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)'; then
  hlaska "Python je moc starý. Instalace se zastavila." "Python is too old. The installation stopped."
  exit 1
fi

hlaska "Stahuji PISM." "Downloading PISM."
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
curl -fsSL "https://github.com/grosiln/pism/archive/refs/heads/main.tar.gz" -o "$TMP/pism.tar.gz"
tar -xzf "$TMP/pism.tar.gz" -C "$TMP"
ZDROJ="$TMP/pism-main/$VETEV"
CIL="/opt/pism"
DATA="/var/lib/pism"

if [ ! -f "$ZDROJ/server.py" ]; then
  hlaska "Instalace nenašla program pro tenhle stroj. Nic dalšího se nemění." "The installation did not find the program for this computer. Nothing further was changed."
  exit 1
fi
KOREN="$TMP/pism-main"
if [ ! -f "$KOREN/otisk.txt" ] || [ ! -f "$KOREN/otisk.sig" ] || [ ! -f "$ZDROJ/pism.pub" ]; then
  hlaska "Instalace nenašla podpis PISM. Nic dalšího se nemění." "The installation did not find the PISM signature. Nothing further was changed."
  exit 1
fi
if ! openssl dgst -sha256 -verify "$ZDROJ/pism.pub" -signature "$KOREN/otisk.sig" "$KOREN/otisk.txt" >/dev/null; then
  hlaska "Podpis PISM nesedí. Nic dalšího se nemění." "The PISM signature does not match. Nothing further was changed."
  exit 1
fi
LICENCE="GrosiStudia License"
LICENCE_OVERENA=0
while read -r otisk cesta; do
  [ -z "${otisk:-}" ] && continue
  case "$otisk" in \#*) continue ;; esac
  cesta="${cesta#\*}"
  if [ ! -f "$KOREN/$cesta" ] || [ "$(sha256sum "$KOREN/$cesta" | awk '{print $1}')" != "$otisk" ]; then
    hlaska "Stažený PISM nesedí s podpisem. Nic dalšího se nemění." "The downloaded PISM does not match the signature. Nothing further was changed."
    exit 1
  fi
  if [ "$cesta" = "$LICENCE" ]; then
    LICENCE_OVERENA=1
  fi
done < "$KOREN/otisk.txt"
if [ "$LICENCE_OVERENA" -ne 1 ]; then
  hlaska "Instalace nenašla ověřený soubor licence." "The installation did not find a verified license file."
  exit 1
fi

hlaska "Připravuji služby." "Preparing the services."
install -d -m 755 "$CIL" "$CIL/web"
install -d -m 700 "$DATA"
install -m 644 "$KOREN/$LICENCE" "$CIL/$LICENCE"

if [ -f /home/pi/pism/data/uzivatele.json ] && [ ! -f "$DATA/uzivatele.json" ]; then
  cp -a /home/pi/pism/data/. "$DATA/"
fi
chmod 700 "$DATA"
if [ -f "$DATA/uzivatele.json" ]; then
  chmod 600 "$DATA/uzivatele.json"
fi
UCTY_BYLY=0
if [ -f "$DATA/uzivatele.json" ]; then
  UCTY_BYLY=1
fi

for soubor in \
  server.py stroj.py raid.py dar.py napoveda.py cas.py sdileni.py sit.py vetrak.py aktualizace.py \
  pomoc.py zaloha.py pism.pub pism-sit pism.service pism-web.service pism-pomoc.service pism-vetrak.service pism-sit.service grosistudio-logo.png
do
  if [ -f "$ZDROJ/$soubor" ]; then
    install -m 644 "$ZDROJ/$soubor" "$CIL/$soubor"
  fi
done
if [ -f "$CIL/pism-sit" ]; then
  chmod 755 "$CIL/pism-sit"
fi
rm -f "$CIL/licence.py" "$CIL/licence_klic.py"

for soubor in index.html app.js style.css preklad.js; do
  install -m 644 "$ZDROJ/web/$soubor" "$CIL/web/$soubor"
done

groupadd -f pism
groupadd -f --system pism-web
if ! id pism-web >/dev/null 2>&1; then
  useradd --system --gid pism-web --home /var/lib/pism --shell /usr/sbin/nologin pism-web
fi
chown -R pism-web:pism-web "$DATA"
chmod 700 "$DATA"
if [ -d /etc/ssh ]; then
  mkdir -p /etc/ssh/sshd_config.d
  printf '%s\n' "# pism" "DenyGroups pism" > /etc/ssh/sshd_config.d/pism.conf
  chmod 644 /etc/ssh/sshd_config.d/pism.conf
  if [ -f /etc/ssh/sshd_config ] && ! grep -q 'sshd_config.d' /etc/ssh/sshd_config && ! grep -q 'DenyGroups pism' /etc/ssh/sshd_config; then
    printf '\n%s\n' "# pism" "DenyGroups pism" >> /etc/ssh/sshd_config
  fi
  systemctl reload ssh >/dev/null 2>&1 || true
fi

install -m 755 "$CIL/pism-sit" /usr/local/sbin/pism-sit
if [ -d /etc/NetworkManager/dispatcher.d ]; then
  install -m 755 "$CIL/pism-sit" /etc/NetworkManager/dispatcher.d/99-pism-sit
fi

install -m 644 "$CIL/pism-pomoc.service" /etc/systemd/system/pism-pomoc.service
if [ -f "$CIL/pism-web.service" ] && [ -f "$CIL/pomoc.py" ]; then
  install -m 644 "$CIL/pism-web.service" /etc/systemd/system/pism.service
else
  install -m 644 "$CIL/pism.service" /etc/systemd/system/pism.service
fi
install -m 644 "$CIL/pism-sit.service" /etc/systemd/system/pism-sit.service

if [ ! -f /etc/samba/pism.conf ]; then
  printf '%s\n' "# pism" > /etc/samba/pism.conf
fi
if [ -f /etc/samba/smb.conf ] && ! grep -q "include = /etc/samba/pism.conf" /etc/samba/smb.conf; then
  printf '\n%s\n' "include = /etc/samba/pism.conf" >> /etc/samba/smb.conf
fi

systemctl disable --now samba-ad-dc >/dev/null 2>&1 || true
systemctl enable --now smbd
systemctl restart smbd
systemctl try-restart nmbd || true

systemctl daemon-reload
systemctl enable pism-pomoc.service
systemctl restart pism-pomoc.service
for _ in 1 2 3 4 5 6 7 8 9 10; do
  [ -S /run/pism/pomoc.sock ] && break
  sleep 1
done
systemctl enable pism.service
systemctl restart pism.service
systemctl enable pism-sit.service
systemctl restart pism-sit.service

if [ "$VETRAK" = "1" ] && [ -f "$CIL/pism-vetrak.service" ]; then
  install -m 644 "$CIL/pism-vetrak.service" /etc/systemd/system/pism-vetrak.service
  systemctl daemon-reload
  systemctl enable pism-vetrak.service
  systemctl restart pism-vetrak.service
else
  systemctl disable --now pism-vetrak.service >/dev/null 2>&1 || true
fi

souhlas_s_odeslanim() {
  local odpoved=""
  if [ ! -r /dev/tty ] || [ ! -w /dev/tty ]; then
    return 1
  fi
  while true; do
    hlaska "Smí instalace poslat tvůrci, že se PISM nainstaloval? Napiš yes, nebo no." "May the installation tell the author that PISM was installed? Type yes or no."
    if ! IFS= read -r odpoved < /dev/tty; then
      return 1
    fi
    odpoved="$(printf '%s' "$odpoved" | tr '[:upper:]' '[:lower:]' | tr -d ' \r')"
    case "$odpoved" in
      yes) return 0 ;;
      no) return 1 ;;
    esac
  done
}

instalace_znacka() {
  local soubor="$DATA/znacka"
  local znacka=""
  if ! souhlas_s_odeslanim; then
    return 0
  fi
  if [ -s "$soubor" ]; then
    znacka="$(tr -d ' \n\r' < "$soubor" || true)"
  fi
  if ! printf '%s' "$znacka" | grep -Eq '^[a-f0-9]{32}$'; then
    install -d -m 700 "$DATA"
    chmod 700 "$DATA"
    znacka="$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')"
    printf '%s\n' "$znacka" > "$soubor"
    chmod 600 "$soubor"
  fi
  curl -fs --max-time 8 -o /dev/null \
    --data-urlencode "znacka=${znacka}" \
    "https://www.7ruzi.cz/pism/oznamit.php" \
    || true
}
instalace_znacka || true

if [ "$UCTY_BYLY" = "1" ]; then
  hlaska "Dosavadní účty a složky zůstaly." "The existing accounts and folders stayed."
else
  hlaska "PISM je prázdné. Nejsou v něm sdílené složky ani připojené disky." "PISM is empty. There are no shared folders or connected disks."
  hlaska "Účet správce je admin. Výchozí heslo je pismnas." "The administrator account is admin. The default password is pismnas."
  hlaska "Po přihlášení se heslo musí hned změnit. Nové heslo má mít aspoň 8 znaků." "After sign-in the password must be changed at once. The new password needs at least 8 characters."
fi

pockej_na_stranku() {
  local i
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
    if curl -kfsS --max-time 2 https://127.0.0.1/api/stav >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  return 1
}

if ! pockej_na_stranku; then
  hlaska "PISM je na stroji, ale stránka se nespustila." "PISM is on the computer, but the page did not start."
  systemctl --no-pager --full status pism.service pism-pomoc.service || true
  exit 1
fi

adresa="$(hostname -I 2>/dev/null | awk '{print $1}')"
if [ -n "${adresa:-}" ]; then
  hlaska "Hotovo. V prohlížeči otevři https://$adresa" "Done. In the browser open https://$adresa"
else
  hlaska "Hotovo. V prohlížeči otevři adresu tohoto stroje." "Done. In the browser open the address of this computer."
fi
hlaska "Je to šifrované https. Za adresu se číslo portu nepíše. Při prvním otevření prohlížeč ukáže varování, že certifikát nezná." "It is encrypted https. The port number is not written after the address. On first open the browser shows a warning that it does not know the certificate."
hlaska "PISM je nainstalované." "PISM is installed."
