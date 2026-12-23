#!/bin/bash
# Priprava stroje pred PISM. Nepotrebuje curl. Doinstaluje nutne veci a spusti instalaci.
set -euo pipefail

# Po "su" bez pomlcky v PATH chybi sbin a s nim groupadd, useradd a dalsi.
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin${PATH:+:$PATH}"

hlaska() {
  printf '%s\n%s\n' "$1" "$2"
}

zastav() {
  hlaska "$1" "$2"
  exit 1
}

ma_adresu() {
  hostname -I 2>/dev/null | awk '{print $1}' | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$'
}

sit_rizena() {
  command -v nmcli >/dev/null 2>&1 || return 1
  systemctl is-active --quiet NetworkManager || return 1
  nmcli -t -f STATE device status 2>/dev/null | grep -Eqv '^(unmanaged)?$'
}

pockej_na_adresu() {
  local i
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
    if ma_adresu; then
      return 0
    fi
    sleep 1
  done
  return 1
}

obnov_puvodni_sit() {
  if [ -f /etc/network/interfaces.pism-zaloha ]; then
    mv /etc/network/interfaces.pism-zaloha /etc/network/interfaces
  fi
  rm -f /etc/NetworkManager/conf.d/pism-sit.conf
  systemctl restart networking >/dev/null 2>&1 || true
}

priprav_spravu_site() {
  if sit_rizena; then
    hlaska "Správa sítě už je připravená." "Network management is already prepared."
    return 0
  fi

  hlaska "Připravuji správu sítě." "Preparing network management."

  mkdir -p /etc/NetworkManager/conf.d
  printf '%s\n' "[ifupdown]" "managed=true" > /etc/NetworkManager/conf.d/pism-sit.conf

  if [ -f /etc/network/interfaces ] && grep -Eq '^[[:space:]]*(iface|auto|allow-)' /etc/network/interfaces; then
    if grep -Eqv '^[[:space:]]*(#|$|auto[[:space:]]+lo|iface[[:space:]]+lo[[:space:]])' /etc/network/interfaces; then
      cp -a /etc/network/interfaces /etc/network/interfaces.pism-zaloha
      printf '%s\n' "# pism" "auto lo" "iface lo inet loopback" > /etc/network/interfaces
    fi
  fi

  systemctl enable NetworkManager >/dev/null 2>&1 || true
  systemctl restart NetworkManager
  sleep 2

  if ! pockej_na_adresu; then
    obnov_puvodni_sit
    zastav "Správu sítě se nepodařilo připravit. Původní síť zůstala. PISM se nenainstalovalo." "Network management could not be prepared. The original network stayed. PISM was not installed."
  fi

  hlaska "Správa sítě je připravená." "Network management is prepared."
}

if [ "$(id -u)" -ne 0 ]; then
  zastav "Spusť to jako správce." "Run this as administrator."
fi

hlaska "Kontroluji stroj." "Checking the computer."

if [ ! -r /etc/os-release ]; then
  zastav "Tohle není podporovaný Debian. Nic se nemění." "This is not a supported Debian. Nothing was changed."
fi
# shellcheck disable=SC1091
. /etc/os-release
case "${ID:-}" in
  debian|raspbian) ;;
  *)
    zastav "Tohle není podporovaný Debian. Nic se nemění." "This is not a supported Debian. Nothing was changed."
    ;;
esac

if ! command -v apt-get >/dev/null 2>&1 || ! command -v systemctl >/dev/null 2>&1; then
  zastav "Chybí apt nebo systemd. Nic se nemění." "apt or systemd is missing. Nothing was changed."
fi

hlaska "Doinstaluji curl, certifikáty a správu sítě. Je potřeba internet." "Installing curl, certificates and network management. Internet is required."
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y curl ca-certificates network-manager

priprav_spravu_site

if ! command -v curl >/dev/null 2>&1 || ! command -v nmcli >/dev/null 2>&1; then
  zastav "Nepodařilo se doinstalovat curl nebo správu sítě. PISM se nenainstalovalo." "curl or network management could not be installed. PISM was not installed."
fi

hlaska "Spouštím instalaci PISM." "Starting PISM installation."
curl -fsSL "https://raw.githubusercontent.com/grosiln/pism/main/instaluj.sh" | bash
