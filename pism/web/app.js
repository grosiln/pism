const vstup = document.querySelector("#vstup");
const plocha = document.querySelector("#plocha");
const formular = document.querySelector("#formular");
const nadpis = document.querySelector("#vstup-nadpis");
const popis = document.querySelector("#vstup-popis");
const ucetPole = document.querySelector("#ucet-pole");
const ucetVstup = document.querySelector("#ucet");
const heslo = document.querySelector("#heslo");
const hesloUkaz = document.querySelector("#heslo-ukaz");
const znovuPole = document.querySelector("#znovu-pole");
const znovu = document.querySelector("#znovu");
const znovuUkaz = document.querySelector("#znovu-ukaz");
const pravidlaHesla = document.querySelector("#pravidla-hesla");
const kontrolaHesla = document.querySelector("#kontrola-hesla");
const povoleneZnakyHesla = document.querySelector("#povolene-znaky-hesla");
const hlaseni = document.querySelector("#hlaseni");
const odeslat = document.querySelector("#odeslat");
const vstupObnovit = document.querySelector("#vstup-obnovit");
const vstupOdhlasit = document.querySelector("#vstup-odhlasit");
const ikony = document.querySelector("#ikony");
const kdo = document.querySelector("#kdo");
const okno = document.querySelector("#okno");
const oknoNazev = document.querySelector("#okno-nazev");
const oknoTelo = document.querySelector("#okno-telo");
const oknoHlaseni = document.querySelector("#okno-hlaseni");
const edit = document.querySelector("#edit");
const editNazev = document.querySelector("#edit-nazev");
const editTelo = document.querySelector("#edit-telo");
const editHlaseni = document.querySelector("#edit-hlaseni");
const editZavrit = document.querySelector("#edit-zavrit");
const oknoZavrit = document.querySelector("#zavrit");
const bezSpravy = document.querySelector("#bez-spravy");
let behOdpocet = 0;
let cekaNaUlozeni = false;
let ulozitRozpracovane = null;
let jeZmena = null;
let ulozeniPriZavreni = true;
let poNavratu = null;
let obnovitSekci = null;
let opustitStranku = false;
const PROC_CEKANI = "Změny se ukládají, aby byly potom vidět. Až odpočet skončí, stránka se znovu načte.";
let jazyk = "cs";
try {
  if (localStorage.getItem("pism-jazyk") === "en") jazyk = "en";
} catch (chyba) {
  jazyk = "cs";
}
document.documentElement.lang = jazyk === "en" ? "en" : "cs";

function t(text) {
  if (typeof pismPreloz === "function") return pismPreloz(text, jazyk);
  return text == null ? "" : String(text);
}

let zmenaHesla = false;
let pravidlaPrvnihoHesla = null;
let stavyPravidelHesla = {};
let ukladamPrvniHeslo = false;
let udajeStroje = { jmeno: "", adresa: "", rezim: "" };
const vstupStroj = document.querySelector("#vstup-stroj");
let otevrenaPolozka = null;
let sitZprava = "";
let casZprava = "";
let smartBeh = 0;
odeslat.disabled = true;

const tvary = {
  sit: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><circle cx="10" cy="24" r="4" fill="currentColor"/><circle cx="24" cy="10" r="4" fill="currentColor"/><circle cx="38" cy="24" r="4" fill="currentColor"/><circle cx="24" cy="38" r="4" fill="currentColor"/><path d="M13 21 L21 13 M27 13 L35 21 M35 27 L27 35 M21 35 L13 27" stroke="currentColor" stroke-width="2" fill="none"/></svg>',
  disky: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><ellipse cx="24" cy="14" rx="14" ry="6" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 14 v16 c0 3.3 6.3 6 14 6 s14-2.7 14-6 V14" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 22 c0 3.3 6.3 6 14 6 s14-2.7 14-6" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  uzivatele: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><circle cx="24" cy="16" r="7" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 38 c2-8 8-12 14-12 s12 4 14 12" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  slozky: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><path d="M6 16 h12 l4 4 h20 v16 H6 z" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  sluzby: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><rect x="8" y="8" width="14" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><rect x="26" y="28" width="14" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M15 20 v8 h18 v-8" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  cas: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><circle cx="24" cy="24" r="14" fill="none" stroke="currentColor" stroke-width="2"/><path d="M24 14 v11 l7 4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  system: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><circle cx="24" cy="24" r="14" fill="none" stroke="currentColor" stroke-width="2"/><path d="M24 20 v12" stroke="currentColor" stroke-width="2"/><circle cx="24" cy="15" r="1.6" fill="currentColor"/></svg>',
  vetrak: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><circle cx="24" cy="24" r="4" fill="none" stroke="currentColor" stroke-width="2"/><path d="M24 8 c8 4 10 10 8 16 M40 24 c-4 8 -10 10 -16 8 M24 40 c-8 -4 -10 -10 -8 -16 M8 24 c4 -8 10 -10 16 -8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  napoveda: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><circle cx="24" cy="24" r="14" fill="none" stroke="currentColor" stroke-width="2"/><path d="M18 19 a6 6 0 1 1 8 5 c-2 1.4-2 2-2 4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><circle cx="24" cy="33" r="1.6" fill="currentColor"/></svg>',
  studio: '<img src="/grosistudio-logo.png" alt="" width="46" height="46">',
  dar: '<svg viewBox="0 0 48 48" width="40" height="40" aria-hidden="true"><path d="M24 40 s-12-7.4-16.5-14.2C4.2 21.2 6.2 15 11.6 13.6 15.4 12.6 18.6 14.2 24 19.2c5.4-5 8.6-6.6 12.4-5.6 5.4 1.4 7.4 7.6 4.1 12.2C36 32.6 24 40 24 40z" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round"/></svg>',
  aktualizace: '<svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true"><path d="M16 18 a12 12 0 1 1-2 10" fill="none" stroke="currentColor" stroke-width="2"/><path d="M16 12 v8 h8" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>'
};

const panely = {
  sit: nactiSit,
  disky: nactiDisky,
  uzivatele: nactiUzivatele,
  slozky: nactiSlozky,
  sluzby: nactiSluzby,
  cas: nactiCas,
  vetrak: nactiVetrak,
  system: nactiSystem,
  napoveda: nactiNapovedu,
  dar: nactiDar,
  aktualizace: nactiAktualizace
};

function el(tag, attrs, deti) {
  const uzel = document.createElement(tag);
  Object.entries(attrs || {}).forEach(([klic, hodnota]) => {
    if (klic === "text" || klic === "textContent") uzel.textContent = t(hodnota);
    else if (klic === "placeholder") uzel.placeholder = t(hodnota);
    else if (klic === "class") uzel.className = hodnota;
    else uzel[klic] = hodnota;
  });
  (deti || []).forEach((dite) => uzel.append(dite));
  return uzel;
}

function ukazHlaseni(text) {
  hlaseni.textContent = t(text || "");
}

function ukazOknoHlaseni(text) {
  oknoHlaseni.textContent = t(text || "");
}

function ukazEditHlaseni(text) {
  editHlaseni.textContent = t(text || "");
}

function zavriEdit() {
  ulozitRozpracovane = null;
  jeZmena = null;
  poNavratu = null;
  edit.classList.add("skryte");
  editTelo.replaceChildren();
  ukazEditHlaseni("");
}

function zrusOdpocet() {
  behOdpocet += 1;
  cekaNaUlozeni = false;
  editZavrit.disabled = false;
  editZavrit.textContent = t("Zavřít");
  oknoZavrit.disabled = false;
  oknoZavrit.textContent = t("Zavřít");
}

function pripravUlozeni(funkce, zmena) {
  ulozitRozpracovane = funkce || null;
  jeZmena = typeof zmena === "function" ? zmena : null;
  poNavratu = null;
}

function textOdpocet(zbyva) {
  return zbyva > 0 ? "Ukládám změny… " + zbyva : "Ukládám změny… ještě chvíli";
}

function hlaskaOdpocet(zbyva) {
  return PROC_CEKANI + (zbyva > 0 ? " " + zbyva : "");
}

async function odejitSUlozenim(nahrazeni) {
  if (cekaNaUlozeni) return;
  const vynuceno = typeof nahrazeni === "function";
  const ulozit = vynuceno ? nahrazeni : ulozitRozpracovane;
  if (!vynuceno && !(jeZmena && jeZmena())) {
    zavriEdit();
    return;
  }
  const beh = ++behOdpocet;
  cekaNaUlozeni = true;
  opustitStranku = false;
  const zamcene = [];
  editTelo.querySelectorAll("button, input, select, textarea").forEach((uzel) => {
    zamcene.push([uzel, uzel.disabled]);
    uzel.disabled = true;
  });
  editZavrit.disabled = true;
  let zbyva = 10;
  let ulozeno = !ulozit;
  let selhani = null;
  function kresli() {
    editZavrit.textContent = t(textOdpocet(zbyva));
    ukazEditHlaseni(hlaskaOdpocet(zbyva));
  }
  kresli();
  const start = Date.now();
  if (ulozit) {
    Promise.resolve().then(ulozit).then(() => {
      ulozeno = true;
    }).catch((chyba) => {
      selhani = chyba;
      ulozeno = true;
    });
  }
  await new Promise((resolve) => {
    const casovac = setInterval(() => {
      if (beh !== behOdpocet) {
        clearInterval(casovac);
        resolve();
        return;
      }
      zbyva = Math.max(0, 10 - Math.floor((Date.now() - start) / 1000));
      kresli();
      if (selhani || opustitStranku || (Date.now() - start >= 10000 && ulozeno)) {
        clearInterval(casovac);
        resolve();
      }
    }, 200);
  });
  if (beh !== behOdpocet || opustitStranku) return;
  if (selhani) {
    cekaNaUlozeni = false;
    editZavrit.disabled = false;
    editZavrit.textContent = t("Zavřít");
    zamcene.forEach(([uzel, byl]) => { uzel.disabled = byl; });
    ukazEditHlaseni(selhani.message || "Nepovedlo se.");
    return;
  }
  const navrat = poNavratu;
  cekaNaUlozeni = false;
  editZavrit.disabled = false;
  editZavrit.textContent = t("Zavřít");
  zavriEdit();
  nactiPrehled();
  try {
    if (navrat) await navrat();
    else if (obnovitSekci) await obnovitSekci();
  } catch (chyba) {
    ukazOknoHlaseni(chyba.message);
  }
}

function zavriRozpracovanyEdit() {
  if (cekaNaUlozeni) return;
  if (ulozeniPriZavreni) odejitSUlozenim();
  else zavriEdit();
}

function odejitZPrehledu() {
  if (cekaNaUlozeni) return;
  if (!edit.classList.contains("skryte")) {
    zavriRozpracovanyEdit();
    return;
  }
  ukazOknoHlaseni("");
  if (jeZmena && jeZmena()) {
    odejitSUlozenim();
    return;
  }
  ulozitRozpracovane = null;
  jeZmena = null;
  okno.classList.add("skryte");
  zastavObnovuDisku();
  nactiPrehled();
}

function otevriEdit(nazev, obsah, { ulozitPriZavreni = true, male = false } = {}) {
  zastavMereni();
  ulozeniPriZavreni = ulozitPriZavreni;
  edit.classList.toggle("edit-male", male);
  edit.dataset.nazev = nazev;
  editNazev.textContent = t(nazev);
  ukazEditHlaseni("");
  editTelo.replaceChildren(obsah);
  edit.classList.remove("skryte");
}

function tlacitkoAkce(nazev, otevrit) {
  const tlacitko = el("button", { type: "button", className: "male", textContent: nazev });
  tlacitko.addEventListener("click", (udalost) => {
    udalost.stopPropagation();
    otevrit();
  });
  return tlacitko;
}

function tlacitkoUpravit(otevrit) {
  const tlacitko = el("button", { type: "button", className: "male", textContent: "Upravit" });
  tlacitko.addEventListener("click", (udalost) => {
    udalost.stopPropagation();
    otevrit();
  });
  return tlacitko;
}

function nastavUkazani(vstup, tlacitko, ukazat) {
  vstup.type = ukazat ? "text" : "password";
  if (!tlacitko) return;
  tlacitko.textContent = t(ukazat ? "Skrýt" : "Ukázat");
  tlacitko.setAttribute("data-cs", ukazat ? "Skrýt" : "Ukázat");
}

function prepniUkazani(vstup, tlacitko) {
  nastavUkazani(vstup, tlacitko, vstup.type === "password");
}

function poleHesla(vstup) {
  const tlacitko = el("button", { type: "button", className: "ukaz-heslo", text: "Ukázat" });
  tlacitko.addEventListener("click", () => prepniUkazani(vstup, tlacitko));
  return el("div", { class: "heslo-rada" }, [vstup, tlacitko]);
}

function ukazStroj() {
  if (!vstupStroj) return;
  vstupStroj.replaceChildren();
  if (udajeStroje.jmeno) {
    const radek = document.createElement("p");
    radek.append(document.createTextNode("hostname "));
    const tucne = document.createElement("strong");
    tucne.textContent = udajeStroje.jmeno;
    radek.append(tucne);
    vstupStroj.append(radek);
  }
  if (udajeStroje.adresa) {
    const radek = document.createElement("p");
    radek.append(document.createTextNode(t("Adresa") + " "));
    const tucne = document.createElement("strong");
    tucne.textContent = udajeStroje.adresa;
    radek.append(tucne);
    if (udajeStroje.rezim === "pevna") radek.append(document.createTextNode(" · " + t("statická")));
    else if (udajeStroje.rezim === "dhcp") radek.append(document.createTextNode(" · DHCP"));
    vstupStroj.append(radek);
  }
}

function aktualizujKontroluHesla() {
  if (!zmenaHesla) return false;
  const pravidla = pravidlaPrvnihoHesla;
  if (!pravidla) {
    odeslat.disabled = true;
    return false;
  }
  const znaky = Array.from(heslo.value);
  const jeCislice = (znak) => znak >= "0" && znak <= "9";
  const jeSpecialni = (znak) => pravidla.specialni_znaky.includes(znak);
  const vysledky = {
    delka: znaky.length >= pravidla.delka,
    velka: znaky.filter((znak) => /\p{Lu}/u.test(znak)).length >= pravidla.velka,
    cislice: znaky.filter(jeCislice).length >= pravidla.cislice,
    specialni: znaky.some(jeSpecialni),
    povolene: znaky.length > 0 && znaky.every((znak) => /[\p{L}\p{M}]/u.test(znak) || jeCislice(znak) || jeSpecialni(znak)),
    shoda: znovu.value !== "" && znovu.value === heslo.value
  };
  Object.entries(vysledky).forEach(([klic, splneno]) => {
    const stav = stavyPravidelHesla[klic];
    const text = t(splneno ? "Splněno" : "Nesplněno");
    if (stav.textContent !== text) stav.textContent = text;
    stav.classList.toggle("splneno", splneno);
  });
  const lzeUlozit = Object.values(vysledky).every(Boolean) && !ukladamPrvniHeslo;
  odeslat.disabled = !lzeUlozit;
  return lzeUlozit;
}

function prelozVstup() {
  nadpis.textContent = t(zmenaHesla ? "Změna hesla" : "Přihlášení");
  popis.textContent = t(zmenaHesla
    ? "Nastav nové heslo správce, nebo obnov konfiguraci ze zálohy."
    : "Napiš účet a heslo.");
  odeslat.textContent = t(zmenaHesla ? "Nastavit nové heslo" : "Vstoupit");
  if (!zmenaHesla) return;
  const pravidla = pravidlaPrvnihoHesla;
  if (!pravidla) {
    ukazHlaseni("Podmínky pro nové heslo se nepodařilo načíst. Obnov stránku.");
    return;
  }
  const popisy = [
    ["delka", t("Alespoň {pocet} znaků").replace("{pocet}", pravidla.delka)],
    ["velka", t("Velká písmena (nejméně {pocet})").replace("{pocet}", pravidla.velka)],
    ["cislice", t("Číslice 0–9 (nejméně {pocet})").replace("{pocet}", pravidla.cislice)],
    ["specialni", t("Alespoň 1 povolený speciální znak")],
    ["povolene", t("Jen písmena, číslice 0–9 a uvedené speciální znaky")],
    ["shoda", t("Obě hesla se shodují")]
  ];
  stavyPravidelHesla = {};
  kontrolaHesla.replaceChildren(...popisy.map(([klic, text]) => {
    const stav = el("span", { class: "stav-hesla" });
    stavyPravidelHesla[klic] = stav;
    return el("li", {}, [document.createTextNode(text + " – "), stav]);
  }));
  povoleneZnakyHesla.textContent = t("Povolené speciální znaky:") + " " + Array.from(pravidla.specialni_znaky).join(" ");
  aktualizujKontroluHesla();
}

function ukazVstup(zmena, pravidla = null) {
  zmenaHesla = !!zmena;
  pravidlaPrvnihoHesla = pravidla;
  plocha.classList.add("skryte");
  okno.classList.add("skryte");
  zastavObnovuDisku();
  zrusOdpocet();
  zavriEdit();
  zastavMereni();
  vstup.classList.remove("skryte");
  ukazStroj();
  ucetPole.classList.toggle("skryte", zmenaHesla);
  ucetVstup.required = !zmenaHesla;
  znovuPole.classList.toggle("skryte", !zmenaHesla);
  znovu.required = zmenaHesla;
  hesloUkaz.classList.toggle("skryte", !zmenaHesla);
  vstupOdhlasit.classList.toggle("skryte", !zmenaHesla);
  vstupObnovit.classList.toggle("skryte", !zmenaHesla);
  pravidlaHesla.classList.toggle("skryte", !zmenaHesla || !pravidla);
  if (zmenaHesla && pravidla) heslo.setAttribute("aria-describedby", "povolene-znaky-hesla");
  else heslo.removeAttribute("aria-describedby");
  odeslat.disabled = zmenaHesla;
  heslo.autocomplete = zmenaHesla ? "new-password" : "current-password";
  ukazHlaseni("");
  heslo.value = "";
  znovu.value = "";
  nastavUkazani(heslo, hesloUkaz, false);
  nastavUkazani(znovu, znovuUkaz, false);
  prelozVstup();
  if (!zmenaHesla && !ucetVstup.value) ucetVstup.value = "admin";
  (zmenaHesla ? heslo : ucetVstup).focus();
}

async function api(cesta, telo) {
  const volby = telo === undefined ? { method: "GET", cache: "no-store" } : {
    method: "POST",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(telo)
  };
  let odpoved;
  try {
    odpoved = await fetch(cesta, volby);
  } catch {
    throw new Error("PISM teď neodpovídá. Zkontroluj připojení.");
  }
  let data;
  try {
    data = await odpoved.json();
  } catch {
    // Chybová odpověď od webového serveru nemusí být ve formátu PISM.
  }
  if (data?.ok === true && odpoved.ok !== false) return data;
  let hlaseni;
  if (data?.ok === false && typeof data.hlaseni === "string" && data.hlaseni.trim()) hlaseni = data.hlaseni;
  else if (odpoved.status === 401) hlaseni = "Nejsi přihlášen.";
  else if (odpoved.status === 403) hlaseni = "K této akci nemáš oprávnění.";
  else if (odpoved.status === 404) hlaseni = "Tato funkce PISM není dostupná.";
  else if (odpoved.status >= 500) hlaseni = "PISM narazilo na chybu při zpracování požadavku.";
  else if (odpoved.ok === false || data?.ok === false) hlaseni = "PISM požadavek odmítlo.";
  else hlaseni = "PISM vrátilo neplatnou odpověď.";
  throw new Error(hlaseni);
}

function pole(nadpisText, hodnota) {
  return el("div", { class: "blok" }, [
    el("h3", { text: nadpisText }),
    el("p", { class: "poznamka", text: hodnota || "—" })
  ]);
}

function radekFormulare(deti) {
  return el("div", { class: "rada" }, deti);
}

function udaj(popis, hodnota) {
  return el("div", { class: "udaj" }, [
    el("span", { class: "udaj-nazev", text: popis }),
    el("span", { text: hodnota || "—" })
  ]);
}

function poleRadku(popis, vstup) {
  return el("label", { class: "udaj" }, [
    el("span", { class: "udaj-nazev", text: popis }),
    vstup
  ]);
}

function blokAdresy(nadpisText, rozhrani, sitData) {
  const adresa = el("input", { type: "text", value: sitData.adresa || "" });
  const maska = el("input", { type: "text", value: sitData.maska || "" });
  const brana = el("input", { type: "text", value: sitData.brana || "" });
  const jmenoRadia = "adresa-" + rozhrani;
  const auto = el("input", { type: "radio", name: jmenoRadia, value: "dhcp" });
  const rucne = el("input", { type: "radio", name: jmenoRadia, value: "pevna" });
  if (sitData.rezim === "pevna") rucne.checked = true;
  else auto.checked = true;
  const upozorneni = el("p", { class: "poznamka", text: "" });
  function jeRucne() { return rucne.checked; }
  function prekresli() {
    const zapnuto = jeRucne();
    adresa.disabled = !zapnuto;
    maska.disabled = !zapnuto;
    brana.disabled = !zapnuto;
    const nova = adresa.value.trim();
    if (zapnuto && rozhrani === "lan" && nova && nova !== (sitData.adresa || "")) {
      upozorneni.textContent = t("Po potvrzení se to uloží hned a zůstane i po restartu. PISM potom otevři na https://" + nova + ".");
      return;
    }
    upozorneni.textContent = t(zapnuto
      ? "Po potvrzení se pevná adresa uloží hned a zůstane i po restartu."
      : "Po potvrzení adresu zase dává router. Řádky zůstanou vidět a uložení zůstane i po restartu.");
  }
  auto.addEventListener("change", prekresli);
  rucne.addEventListener("change", prekresli);
  adresa.addEventListener("input", prekresli);
  const tlacitko = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  tlacitko.addEventListener("click", () => odejitSUlozenim());
  pripravUlozeni(async () => {
    const nova = adresa.value.trim();
    const meniLan = rozhrani === "lan" && jeRucne() && nova && nova !== (sitData.adresa || "");
    await api("/api/sit/adresa", {
      rozhrani: rozhrani,
      rezim: jeRucne() ? "pevna" : "dhcp",
      adresa: adresa.value,
      maska: maska.value,
      brana: brana.value
    });
    sitZprava = "Uloženo. Nastavení zůstane i po restartu.";
    if (meniLan && location.hostname === (sitData.adresa || "")) {
      opustitStranku = true;
      location.href = "https://" + nova + "/";
    }
  }, () => {
    const rezim = jeRucne() ? "pevna" : "dhcp";
    const puvodni = sitData.rezim === "pevna" ? "pevna" : "dhcp";
    if (rezim !== puvodni) return true;
    if (rezim !== "pevna") return false;
    return adresa.value.trim() !== (sitData.adresa || "")
      || maska.value.trim() !== (sitData.maska || "")
      || brana.value.trim() !== (sitData.brana || "");
  });
  prekresli();
  const deti = [
    el("h3", { text: nadpisText }),
    el("div", { class: "volby" }, [
      el("label", { class: "volba" }, [auto, el("span", { text: "Získat adresu automaticky" })]),
      el("label", { class: "volba" }, [rucne, el("span", { text: "Nastavit adresu ručně" })])
    ]),
    poleRadku("IP adresa:", adresa),
    poleRadku("maska:", maska),
    poleRadku("brána:", brana),
    udaj("DNS:", sitData.dns1),
    udaj("druhé DNS:", sitData.dns2)
  ];
  if (rozhrani === "wifi") {
    deti.push(udaj("jméno sítě:", sitData.sit), udaj("signál:", sitData.signal));
  }
  deti.push(udaj("stav:", sitData.stav));
  if (!sitData.lze) {
    auto.disabled = true;
    rucne.disabled = true;
    adresa.disabled = true;
    maska.disabled = true;
    brana.disabled = true;
    tlacitko.disabled = true;
    let text = "Kabel není připojený.";
    if (rozhrani === "wifi") {
      text = sitData.potlacena
        ? "Kabel má přednost. Síť je uložená a Wi-Fi je potlačená. Až kabel nebude zapojený, přihlásí se sama."
        : "Nejdřív se připoj k Wi-Fi. Adresa patří k síti, ke které jsi připojený.";
    }
    deti.push(el("p", { class: "poznamka", text: text }));
    pripravUlozeni(null);
  } else {
    deti.push(upozorneni, tlacitko);
  }
  return el("div", { class: "blok" }, deti);
}

function radekPrehledu(nazev, stav, otevrit) {
  return el("tr", {}, [
    el("td", { text: nazev }),
    el("td", { text: stav || "—" }),
    el("td", {}, [tlacitkoUpravit(otevrit)])
  ]);
}

function otevriJmenoSite(data) {
  const puvodniJmeno = data.jmeno || "";
  const jmeno = el("input", { type: "text", value: puvodniJmeno });
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  otevriEdit("Jméno zařízení", el("div", {}, [
    poleRadku("jméno:", jmeno),
    ulozit
  ]));
  pripravUlozeni(async () => {
    await api("/api/sit/jmeno", { jmeno: jmeno.value });
    sitZprava = "Uloženo. Nastavení zůstane i po restartu.";
  }, () => jmeno.value.trim() !== puvodniJmeno.trim());
}

function otevriSpolecne(data) {
  const vychozi = el("select");
  vychozi.append(el("option", { value: "lan", text: "Kabel" }));
  const volbaWifi = el("option", { value: "wifi", text: "Wi-Fi" });
  if (data.kabel) volbaWifi.disabled = true;
  vychozi.append(volbaWifi);
  if (!data.kabel) vychozi.options[0].disabled = true;
  vychozi.value = data.kabel ? "lan" : "wifi";
  const puvodniSit = { vychozi: vychozi.value, dns1: (data.obecne && data.obecne.dns1) || "", dns2: (data.obecne && data.obecne.dns2) || "" };
  const dns1 = el("input", { type: "text", value: (data.obecne && data.obecne.dns1) || "" });
  const dns2 = el("input", { type: "text", value: (data.obecne && data.obecne.dns2) || "" });
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  otevriEdit("Společné", el("div", {}, [
    poleRadku("ven se chodí přes:", vychozi),
    poleRadku("DNS:", dns1),
    poleRadku("druhé DNS:", dns2),
    el("p", { class: "poznamka", text: "Když je kabel zapojený, Wi-Fi je potlačená. Po restartu bez kabelu se sama přihlásí do uložené sítě. DNS platí pro obojí a zůstane i po restartu." }),
    ulozit
  ]));
  pripravUlozeni(async () => {
    await api("/api/sit/obecne", { vychozi: vychozi.value, dns: dns1.value, dns2: dns2.value });
    sitZprava = "Uloženo. Nastavení zůstane i po restartu.";
  }, () => vychozi.value !== puvodniSit.vychozi || dns1.value.trim() !== puvodniSit.dns1.trim() || dns2.value.trim() !== puvodniSit.dns2.trim());
}

function otevriWifiPripojeni() {
  const ssid = el("input", { type: "text", placeholder: "Jméno sítě" });
  const hesloSite = el("input", { type: "password", placeholder: "Heslo sítě", autocomplete: "off" });
  const pripoj = el("button", { type: "button", className: "male", textContent: "Připojit" });
  const hledat = el("button", { type: "button", className: "male", textContent: "Najít sítě" });
  const seznam = el("div", { class: "telo" });
  hledat.addEventListener("click", async () => {
    ukazEditHlaseni("");
    hledat.disabled = true;
    hledat.textContent = t("Hledám sítě…");
    seznam.replaceChildren();
    try {
      const site = await api("/api/wifi");
      (site.site || []).forEach((sit) => {
        const tlacitko = el("button", {
          type: "button",
          className: "sit-tlac",
          textContent: sit.ssid + " · signál " + sit.signal
        });
        tlacitko.addEventListener("click", () => { ssid.value = sit.ssid; hesloSite.focus(); });
        seznam.append(el("div", { class: "blok" }, [tlacitko]));
      });
      if (!seznam.childElementCount) seznam.append(el("p", { class: "poznamka", text: "Žádná síť na dosah." }));
    } catch (chyba) {
      ukazEditHlaseni(chyba.message);
    }
    hledat.disabled = false;
    hledat.textContent = t("Najít sítě");
  });
  pripoj.addEventListener("click", () => odejitSUlozenim());
  otevriEdit("Připojit Wi-Fi", el("div", {}, [
    el("p", { class: "poznamka", text: "Síť se uloží do zařízení. Dokud je kabel zapojený, Wi-Fi zůstane potlačená." }),
    radekFormulare([ssid, hesloSite, pripoj]),
    hledat,
    seznam
  ]));
  pripravUlozeni(async () => {
    const vysledek = await api("/api/sit/wifi", { ssid: ssid.value, heslo: hesloSite.value });
    sitZprava = vysledek.wifi && vysledek.wifi.potlacena
      ? "Síť je uložená do zařízení. Dokud je kabel zapojený, Wi-Fi zůstane potlačená. Až kabel nebude, přihlásí se sama."
      : "Wi-Fi je připojená. Po restartu bez kabelu se přihlásí sama.";
  }, () => ssid.value.trim() !== "" || hesloSite.value !== "");
}

async function nactiSit() {
  const data = await api("/api/sit");
  const spolecne = (data.obecne && data.obecne.vychozi) === "wifi" ? "Wi-Fi" : "Kabel";
  const dns = [data.obecne && data.obecne.dns1, data.obecne && data.obecne.dns2].filter(Boolean).join(", ");
  const wifiStav = data.wifi && data.wifi.potlacena
    ? "potlačená" + (data.wifi.sit ? " · " + data.wifi.sit : "")
    : ((data.wifi && data.wifi.sit) || (data.wifi && data.wifi.stav) || "—");
  const tabulka = el("table", { class: "prehled" });
  tabulka.append(el("thead", {}, [
    el("tr", {}, [el("th", { text: "Položka" }), el("th", { text: "Stav" }), el("th", { text: "" })])
  ]), el("tbody", {}, [
    radekPrehledu("Jméno zařízení", data.jmeno, () => otevriJmenoSite(data)),
    radekPrehledu("Společné", spolecne + (dns ? " · " + dns : ""), () => otevriSpolecne(data)),
    radekPrehledu("Kabel", (data.lan && data.lan.adresa) || (data.lan && data.lan.stav) || "—", () => otevriEdit("Kabel", blokAdresy("Kabel", "lan", data.lan))),
    radekPrehledu("Wi-Fi", wifiStav, () => otevriEdit("Wi-Fi", blokAdresy("Wi-Fi", "wifi", data.wifi))),
    radekPrehledu("Připojit Wi-Fi", "", otevriWifiPripojeni)
  ]));
  const zprava = sitZprava;
  sitZprava = "";
  oknoTelo.replaceChildren(
    ...(zprava ? [el("p", { class: "poznamka na-sirku", text: zprava })] : []),
    el("div", { class: "blok na-sirku" }, [tabulka])
  );
}

function textDisku(disk) {
  if (disk.systemovy) {
    const casti = [];
    if (disk.pripojeni) casti.push(disk.pripojeni);
    if (disk.volno) casti.push("volno " + disk.volno);
    return casti.join(" · ") || "—";
  }
  const casti = [disk.model, disk.velikost, disk.pripojeni].filter(Boolean);
  if (disk.volno) casti.push("volno " + disk.volno);
  else if (disk.poznamka) casti.push(disk.poznamka);
  return casti.join(" · ");
}

function popisMista(disk) {
  if (!disk) return "Datový disk";
  if (disk.klic === "zrcadlo" || (disk.cleny && disk.cleny.length)) {
    return ["Zrcadlo", ...(disk.cleny || [])].filter(Boolean).join(" · ");
  }
  return [disk.model, disk.velikost, disk.pripojeni].filter(Boolean).join(" · ") || "Datový disk";
}

function kartaZrcadla(disk) {
  const deti = [el("h3", { text: "Zrcadlo" })];
  if (disk.stav_text) deti.push(el("p", { class: "poznamka", text: disk.stav_text }));
  if (disk.skladani_rychlost) deti.push(el("p", { class: "poznamka", text: "Rychlost " + disk.skladani_rychlost + "." }));
  if (disk.skladani_zbyva) deti.push(el("p", { class: "poznamka", text: "Zbývá " + disk.skladani_zbyva + "." }));
  const cleny = disk.cleny_disky || [];
  if (cleny.length) {
    cleny.forEach((clen) => {
      deti.push(el("div", { class: "rada-disku" }, [
        el("p", { class: "poznamka", text: clen.model }),
        tlacitkoSmart(clen.klic)
      ]));
    });
  } else {
    (disk.cleny || []).forEach((clen) => deti.push(el("p", { class: "poznamka", text: clen })));
  }
  if (disk.velikost) deti.push(el("p", { class: "poznamka", text: disk.velikost }));
  if (disk.pripojeno && disk.volno) deti.push(el("p", { class: "poznamka", text: "volno " + disk.volno }));
  else if (disk.poznamka) deti.push(el("p", { class: "poznamka", text: disk.poznamka }));
  const akce = [
    tlacitkoAkce("Odebrat", otevriOdebraniZrcadla),
    tlacitkoAkce("Formát", otevriFormatZrcadla)
  ];
  if (!disk.pripojeno) {
    const pripojit = el("button", { type: "button", className: "male", textContent: "Připojit" });
    pripojit.addEventListener("click", async () => {
      pripojit.disabled = true;
      try {
        await api("/api/disky/raid/pripojit", {});
        await nactiDisky();
      } catch (chyba) {
        pripojit.disabled = false;
        ukazOknoHlaseni(chyba.message);
      }
    });
    akce.push(pripojit);
  }
  deti.push(el("div", { class: "akce" }, akce));
  return el("div", { class: "blok" }, deti);
}

function otevriHlaseniDisku(nazev, text) {
  otevriEdit(nazev, el("div", {}, [el("p", { class: "poznamka", text: text })]));
  pripravUlozeni(null);
}

async function otevriPridatDisk() {
  otevriHlaseniDisku("Přidat disk", "Načítám…");
  const nacitani = editTelo.firstElementChild;
  const staleOtevreno = () => !edit.classList.contains("skryte") && editTelo.firstElementChild === nacitani;
  let data;
  try {
    data = await api("/api/disky/k-pridani");
  } catch (chyba) {
    if (staleOtevreno()) otevriHlaseniDisku("Přidat disk", chyba.message);
    return;
  }
  if (!staleOtevreno()) return;
  const kandidati = data.kandidati || [];
  if (!kandidati.length) {
    otevriHlaseniDisku("Přidat disk", "Není disk k dispozici.");
    return;
  }
  const deti = kandidati.map((disk) => {
    const cil = { disk: disk.jmeno, totoznost: disk.totoznost };
    const obsah = [el("h3", { text: [disk.jmeno, disk.model, disk.velikost, disk.pripojeni].filter(Boolean).join(" · ") })];
    if (disk.hlaseni) obsah.push(el("p", { class: "poznamka", text: disk.hlaseni }));
    for (const oddil of disk.oddily || []) {
      obsah.push(radekFormulare([
        el("span", { text: [oddil.jmeno, oddil.nazev, oddil.velikost, "ext4"].filter(Boolean).join(" · ") }),
        tlacitkoAkce("Připojit bez mazání", () => odejitSUlozenim(() => api("/api/disky/pripojit", {
          ...cil, oddil: oddil.jmeno, uuid: oddil.uuid
        })))
      ]));
    }
    if (disk.format) {
      obsah.push(tlacitkoAkce("Naformátovat na ext4", () => otevriPotvrzeni(
        "Naformátovat na ext4",
        [
          t("Vybraný disk:") + " " + [disk.jmeno, disk.model, disk.velikost, disk.pripojeni].filter(Boolean).join(" · "),
          "PISM smaže všechna data na vybraném disku, vytvoří jeden oddíl ext4 a připraví ho pro sdílení."
        ],
        "SMAZAT",
        "Naformátovat na ext4",
        (potvrzeni) => api("/api/disky/svazek", { ...cil, potvrzeni })
      )));
    }
    return el("div", { class: "blok" }, obsah);
  });
  otevriEdit("Přidat disk", el("div", {}, deti));
  pripravUlozeni(null);
}

function tlacitkoSmart(klic) {
  const tlacitko = el("button", { type: "button", className: "male", textContent: "SMART" });
  tlacitko.addEventListener("click", (udalost) => {
    udalost.stopPropagation();
    otevriSmart(klic);
  });
  return tlacitko;
}

async function otevriSmart(klic) {
  const beh = ++smartBeh;
  otevriEdit("SMART", el("p", { class: "poznamka", text: "Čtu informace o disku…" }));
  pripravUlozeni(null);
  try {
    const data = await api(klic ? "/api/disky/smart?disk=" + encodeURIComponent(klic) : "/api/disky/smart");
    if (beh !== smartBeh || edit.classList.contains("skryte") || edit.dataset.nazev !== "SMART") return;
    const deti = [];
    if (data.lze && data.stav_text) deti.push(el("h3", { text: data.stav_text }));
    deti.push(el("p", { class: "poznamka", text: data.veta || "Z tohoto disku SMART nejde přečíst." }));
    if (data.lze) {
      deti.push(pole("Disk", data.model));
      deti.push(pole("Teplota", data.teplota));
      deti.push(pole("V provozu", data.beh));
      deti.push(pole("Poškozená místa", data.mista));
    }
    editTelo.replaceChildren(...deti);
  } catch (chyba) {
    if (beh === smartBeh && !edit.classList.contains("skryte")) ukazEditHlaseni(chyba.message);
  }
}

function otevriPotvrzeni(nazev, vety, slovo, tlacitkoNazev, potvrdit) {
  const potvrzeni = el("input", { type: "text", placeholder: slovo, autocomplete: "off" });
  const tlacitko = el("button", { type: "button", className: "nebezpeci", textContent: tlacitkoNazev });
  tlacitko.addEventListener("click", () => odejitSUlozenim(async () => {
    if (potvrzeni.value !== t(slovo)) throw new Error("Pro potvrzení napiš " + slovo + ".");
    await potvrdit(potvrzeni.value);
  }));
  otevriEdit(nazev, el("div", {}, [
    ...vety.map((text) => el("p", { class: "poznamka", text })),
    el("p", { class: "poznamka", text: "Pro potvrzení napiš " + slovo + "." }),
    radekFormulare([potvrzeni, tlacitko])
  ]));
  pripravUlozeni(null);
}

function otevriOdebrani(nazev, uvod, bez, se, zaskrtnuti, potvrdit, lzeSmazat = true) {
  const zaskrt = el("input", { type: "checkbox" });
  const veta = el("p", { class: "poznamka", text: bez });
  zaskrt.addEventListener("change", () => {
    veta.textContent = t(zaskrt.checked ? se : bez);
  });
  const potvrzeni = el("input", { type: "text", placeholder: "ODEBRAT", autocomplete: "off" });
  const tlacitko = el("button", { type: "button", className: "nebezpeci", textContent: "Odebrat" });
  tlacitko.addEventListener("click", () => odejitSUlozenim(async () => {
    if (potvrzeni.value !== t("ODEBRAT")) throw new Error("Pro odebrání napiš ODEBRAT.");
    await potvrdit(zaskrt.checked, potvrzeni.value);
  }));
  otevriEdit(nazev, el("div", {}, [
    ...uvod.map((text) => el("p", { class: "poznamka", text })),
    ...(lzeSmazat ? [el("label", { class: "volba" }, [zaskrt, el("span", { text: zaskrtnuti })])] : []),
    veta,
    el("p", { class: "poznamka", text: "Pro potvrzení napiš ODEBRAT." }),
    radekFormulare([potvrzeni, tlacitko])
  ]));
  pripravUlozeni(null);
}

function otevriOdebraniDisku(klic, model, lzeSmazat, oddil) {
  otevriOdebrani(
    model ? "Odebrat " + model : "Odebrat disk",
    [oddil ? "Oddíl se odpojí od PISM. Ostatní oddíly se nezmění."
      : "Disk se vyřadí z PISM. Složky na něm ze seznamu zmizí. Ostatní disky i zrcadlo zůstanou. Účty zůstanou."],
    oddil ? "Data na oddílu zůstanou." : "Disk se nesmaže a data na něm zůstanou. Jiný Linux je přečte přímo. Ve Windows se samy neotevřou.",
    "Disk se smaže a data nejdou vrátit.",
    "Smazat data na disku",
    (smazat, potvrzeni) => api("/api/disky/odebrat", { potvrzeni, disk: klic || "hlavni", smazat }),
    lzeSmazat
  );
}

function otevriFormatDisku(klic, model) {
  otevriPotvrzeni(
    model ? "Formát " + model : "Formát",
    ["Formát disk smaže a data nejdou vrátit. Disk v PISM zůstane, jen prázdný. Složky na něm ze seznamu zmizí. Ostatní disky i zrcadlo zůstanou. Účty zůstanou."],
    "SMAZAT",
    "Formátovat",
    (potvrzeni) => api("/api/disky/format", { potvrzeni, disk: klic || "hlavni" })
  );
}

function otevriOdebraniZrcadla() {
  otevriOdebrani(
    "Odebrat zrcadlo",
    ["Zrcadlo se vyřadí z PISM. Složky na něm ze seznamu zmizí. Oba disky odejdou z konfigurace. Ostatní disky zůstanou. Účty zůstanou."],
    "Disky se nesmažou a data na nich zůstanou. Jiný Linux je přečte, když zrcadlo znovu složí. Stačí i jeden disk. Ve Windows se samy neotevřou.",
    "Disky se smažou a data nejdou vrátit.",
    "Smazat data na discích",
    (smazat, potvrzeni) => api("/api/disky/raid/odebrat", { potvrzeni, smazat })
  );
}

function otevriFormatZrcadla() {
  otevriPotvrzeni(
    "Formát zrcadla",
    ["Formát zrcadlo smaže a data nejdou vrátit. Zrcadlo v PISM zůstane, jen prázdné. Složky na něm ze seznamu zmizí. Ostatní disky zůstanou. Účty zůstanou."],
    "SMAZAT",
    "Formátovat",
    (potvrzeni) => api("/api/disky/raid/format", { potvrzeni })
  );
}

function otevriKonfiguraciRaidu() {
  otevriEdit("Konfigurace soft RAID", el("p", { class: "poznamka", text: "Načítám…" }));
  pripravUlozeni(null);
  api("/api/disky/raid/konfigurace").then((data) => {
    if (edit.classList.contains("skryte") || edit.dataset.nazev !== "Konfigurace soft RAID") return;
    const deti = (data.vety || []).map((veta) => el("p", { class: "poznamka", text: veta }));
    const boxy = [];
    const vyber = el("div");
    const doplnek = el("p", { class: "poznamka", text: "" });
    (data.disky || []).forEach((disk) => {
      const text = [disk.model, disk.velikost, disk.pripojeni, disk.sdileni ? "má sdílení" : ""].filter(Boolean).join(" · ");
      if (!data.lze) {
        deti.push(el("p", { class: "poznamka", text }));
        return;
      }
      const box = el("input", { type: "checkbox" });
      box.addEventListener("change", () => {
        const oznacene = boxy.filter((polozka) => polozka.box.checked).map((polozka) => polozka.disk);
        const bere = oznacene.some((polozka) => polozka.sdileni);
        if (bere) {
          const nazvy = (data.slozky || []).join(", ");
          doplnek.textContent = t(nazvy
            ? "Zruší se složky: " + nazvy + ". Práva uživatelů k nim zmizí. Účty zůstanou. Data na obou discích se smažou."
            : "Sdílení na vybraném disku se zruší. Účty zůstanou. Data na obou discích se smažou.");
        } else if (oznacene.length) {
          doplnek.textContent = t("Stávající sdílení zůstane. Data na vybraných discích se smažou.");
        } else {
          doplnek.textContent = "";
        }
      });
      boxy.push({ box, disk });
      vyber.append(el("label", { class: "volba" }, [box, el("span", { text })]));
    });
    if (data.lze) {
      const potvrzeni = el("input", { type: "text", placeholder: "SMAZAT", autocomplete: "off" });
      const ulozit = el("button", { type: "button", className: "nebezpeci", textContent: "Potvrdit a založit" });
      ulozit.addEventListener("click", () => odejitSUlozenim(async () => {
        const oznacene = boxy.filter((polozka) => polozka.box.checked).map((polozka) => polozka.disk);
        if (oznacene.length !== 2 || !oznacene[0].klic || oznacene[0].klic !== oznacene[1].klic) {
          throw new Error("Vyber dva disky se stejnou kapacitou.");
        }
        if (potvrzeni.value !== t("SMAZAT")) throw new Error("Pro založení zrcadla napiš SMAZAT.");
        await api("/api/disky/raid/zalozit", {
          potvrzeni: potvrzeni.value,
          disky: oznacene.map((disk) => disk.jmeno)
        });
      }));
      deti.push(vyber, doplnek, el("p", { class: "poznamka", text: "Pro potvrzení napiš SMAZAT." }), radekFormulare([potvrzeni, ulozit]));
    }
    editTelo.replaceChildren(el("div", {}, deti));
    pripravUlozeni(null);
  }).catch((chyba) => {
    if (!edit.classList.contains("skryte")) ukazEditHlaseni(chyba.message);
  });
}

async function otevriBetaRaid() {
  otevriEdit("BETA RAID", el("p", { class: "poznamka", text: "Načítám…" }));
  pripravUlozeni(null);
  try {
    const data = await api("/api/disky/raid");
    if (edit.classList.contains("skryte") || edit.dataset.nazev !== "BETA RAID") return;
    const beru = el("button", { type: "button", className: "male", textContent: data.beru });
    beru.addEventListener("click", () => otevriKonfiguraciRaidu());
    editTelo.replaceChildren(el("div", {}, [
      el("p", { class: "poznamka", text: data.uvod || "" }),
      el("p", { class: "poznamka", text: data.upozorneni || "" }),
      ...(data.problemy || []).map((veta) => el("p", { class: "poznamka", text: veta })),
      beru
    ]));
  } catch (chyba) {
    if (!edit.classList.contains("skryte")) ukazEditHlaseni(chyba.message);
  }
}

let diskyCasovac = 0;

function zastavObnovuDisku() {
  if (diskyCasovac) {
    clearTimeout(diskyCasovac);
    diskyCasovac = 0;
  }
}

async function nactiDisky() {
  zastavObnovuDisku();
  const data = await api("/api/disky");
  const seznam = el("div", { class: "disky-seznam" });
  (data.disky || []).forEach((disk) => {
    if (disk.zrcadlo) {
      seznam.append(kartaZrcadla(disk));
      return;
    }
    const deti = [
      el("h3", { text: disk.nazev }),
      el("p", { class: "poznamka", text: textDisku(disk) })
    ];
    if (!disk.systemovy) {
      const oddil = disk.pripojeny_oddil;
      if (oddil) deti.push(el("p", { class: "poznamka", text: t("Připojený oddíl:") + " " + oddil }));
      deti.push(el("div", { class: "akce" }, [
        tlacitkoAkce("Odebrat", () => otevriOdebraniDisku(disk.klic, disk.model, disk.lze_formatovat, oddil)),
        ...(disk.lze_formatovat ? [tlacitkoAkce("Formát", () => otevriFormatDisku(disk.klic, disk.model))] : []),
        tlacitkoSmart(disk.klic)
      ]));
    }
    seznam.append(el("div", { class: "blok" }, deti));
  });
  const pridat = el("button", { type: "button", className: "male", textContent: "Přidat disk" });
  const raid = el("button", { type: "button", className: "male", textContent: "BETA RAID" });
  pridat.addEventListener("click", () => otevriPridatDisk());
  raid.addEventListener("click", () => otevriBetaRaid());
  oknoTelo.replaceChildren(
    el("div", { class: "na-sirku" }, [seznam]),
    el("div", { class: "akce na-sirku" }, [pridat, raid])
  );
  if ((data.disky || []).some((disk) => disk.skladani) && !okno.classList.contains("skryte") && okno.dataset.nazev === "Disky") {
    diskyCasovac = setTimeout(() => {
      nactiDisky().catch(() => {});
    }, 3000);
  }
}

let uzivateleVyber = "";
let uzivateleSeznam = [];

function typText(typ) {
  return typ === "spravce" ? "správce" : "uživatel";
}

function ucetZapnuty(ucet) {
  return ucet.aktivni !== false;
}

function posledniSpravce(ucet) {
  const spravci = uzivateleSeznam.filter((polozka) => polozka.typ === "spravce" && ucetZapnuty(polozka));
  return ucet.typ === "spravce" && ucetZapnuty(ucet) && spravci.length <= 1;
}

function stavUctu(ucet) {
  return ucetZapnuty(ucet) ? "zapnutý" : "vypnutý";
}

function vykresliUzivatele() {
  const tabulka = el("table", { class: "prehled" });
  const telo = el("tbody");
  uzivateleSeznam.forEach((ucet) => {
    const radek = el("tr", {}, [
      el("td", { text: ucet.ucet }),
      el("td", { text: typText(ucet.typ) }),
      el("td", { text: stavUctu(ucet) })
    ]);
    if (ucet.ucet === uzivateleVyber) radek.classList.add("vybrano");
    radek.addEventListener("click", () => {
      uzivateleVyber = ucet.ucet;
      vykresliUzivatele();
    });
    radek.addEventListener("dblclick", () => {
      uzivateleVyber = ucet.ucet;
      otevriUcet(ucet);
    });
    telo.append(radek);
  });
  tabulka.append(el("thead", {}, [
    el("tr", {}, [el("th", { text: "Účet" }), el("th", { text: "Typ" }), el("th", { text: "Stav" })])
  ]), telo);
  const pridat = el("button", { type: "button", className: "male", textContent: "Přidat" });
  const upravit = el("button", { type: "button", className: "male", textContent: "Upravit", disabled: !uzivateleVyber });
  pridat.addEventListener("click", otevriNovyUcet);
  upravit.addEventListener("click", () => {
    const ucet = uzivateleSeznam.find((polozka) => polozka.ucet === uzivateleVyber);
    if (ucet) otevriUcet(ucet);
  });
  oknoTelo.replaceChildren(el("div", { class: "blok na-sirku" }, [
    tabulka,
    el("div", { class: "akce" }, [pridat, upravit])
  ]));
}

async function nactiUzivatele() {
  const data = await api("/api/uzivatele");
  uzivateleSeznam = (data.ucty || []).slice().sort((a, b) => {
    if (a.typ !== b.typ) return a.typ === "spravce" ? -1 : 1;
    return a.ucet.localeCompare(b.ucet, "cs");
  });
  if (!uzivateleSeznam.some((ucet) => ucet.ucet === uzivateleVyber)) uzivateleVyber = "";
  vykresliUzivatele();
}

function volbaTypu(aktualni, posledni) {
  const spravce = el("input", { type: "radio", name: "typ-uctu", value: "spravce" });
  const uzivatel = el("input", { type: "radio", name: "typ-uctu", value: "uzivatel" });
  spravce.checked = aktualni === "spravce";
  uzivatel.checked = aktualni !== "spravce";
  if (posledni) uzivatel.disabled = true;
  return { spravce, uzivatel, blok: el("div", { class: "volby" }, [
    el("label", { class: "volba" }, [spravce, el("span", { text: "Správce" })]),
    el("label", { class: "volba" }, [uzivatel, el("span", { text: "Uživatel" })])
  ]) };
}

function otevriNovyUcet() {
  const jmeno = el("input", { type: "text", placeholder: "Účet" });
  const hesloUctu = el("input", { type: "password", placeholder: "Heslo", autocomplete: "new-password" });
  const typ = volbaTypu("uzivatel", false);
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  otevriEdit("Nový účet", el("div", {}, [
    el("p", { class: "poznamka", text: "Správce spravuje PISM. Uživatel slouží ke složkám a službám." }),
    poleRadku("účet:", jmeno),
    poleRadku("heslo:", poleHesla(hesloUctu)),
    poleRadku("typ účtu:", typ.blok),
    ulozit
  ]), { ulozitPriZavreni: false });
  pripravUlozeni(async () => {
    await api("/api/uzivatele", {
      ucet: jmeno.value,
      heslo: hesloUctu.value,
      typ: typ.spravce.checked ? "spravce" : "uzivatel"
    });
    uzivateleVyber = jmeno.value.trim().toLowerCase();
  }, () => jmeno.value.trim() !== "" || hesloUctu.value !== "" || typ.spravce.checked);
}

function otevriUcet(ucet) {
  const posledni = posledniSpravce(ucet);
  const typ = volbaTypu(ucet.typ, posledni);
  const zap = el("input", { type: "radio", name: "stav-uctu" });
  const vyp = el("input", { type: "radio", name: "stav-uctu" });
  zap.checked = ucetZapnuty(ucet);
  vyp.checked = !ucetZapnuty(ucet);
  if (posledni) vyp.disabled = true;
  const nove = el("input", { type: "password", placeholder: "Nové heslo", autocomplete: "new-password" });
  const novePole = poleHesla(nove);
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  const smazat = el("button", {
    type: "button",
    className: "nebezpeci",
    textContent: "Smazat uživatele",
    disabled: posledni
  });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  smazat.addEventListener("click", () => odejitSUlozenim(async () => {
    await api("/api/uzivatele/smazat", { ucet: ucet.ucet });
    if (uzivateleVyber === ucet.ucet) uzivateleVyber = "";
  }));
  otevriEdit("Účet " + ucet.ucet, el("div", {}, [
    poleRadku("typ účtu:", typ.blok),
    poleRadku("stav účtu:", el("div", { class: "volby" }, [
      el("label", { class: "volba" }, [zap, el("span", { text: "Zapnout" })]),
      el("label", { class: "volba" }, [vyp, el("span", { text: "Vypnout" })])
    ])),
    poleRadku("nové heslo:", novePole),
    el("p", { class: "poznamka", text: posledni
      ? "Posledního správce nejde změnit na uživatele, vypnout ani smazat. Heslo vyplň, jen když ho měníš."
      : "Heslo vyplň, jen když ho měníš. Vypnutý účet zůstane v seznamu a do PISM, do sdílení ani do FTP se nedostane. Smazání nechá složky být a přístup k nim zmizí." }),
    el("div", { class: "akce" }, [ulozit, smazat])
  ]), { ulozitPriZavreni: false });
  pripravUlozeni(async () => {
    const novyTyp = typ.spravce.checked ? "spravce" : "uzivatel";
    await api("/api/uzivatele/upravit", {
      ucet: ucet.ucet,
      typ: novyTyp,
      heslo: nove.value,
      aktivni: zap.checked
    });
    if (ucet.ucet === kdo.textContent && (!zap.checked || novyTyp === "uzivatel")) {
      poNavratu = async () => {
        okno.classList.add("skryte");
        await nacti();
      };
    }
  }, () => nove.value !== ""
    || (typ.spravce.checked ? "spravce" : "uzivatel") !== (ucet.typ === "spravce" ? "spravce" : "uzivatel")
    || zap.checked !== ucetZapnuty(ucet));
}

function volbaPrava(aktualni) {
  const vyber = el("select");
  [["nic", "nemá přístup"], ["cteni", "pouze čtení"], ["zapis", "plný přístup"]].forEach(([hodnota, text]) => {
    const moznost = el("option", { value: hodnota, text: text });
    if (hodnota === aktualni) moznost.selected = true;
    vyber.append(moznost);
  });
  return vyber;
}

function textPrava(pravo) {
  if (pravo === "zapis") return "plný přístup";
  if (pravo === "cteni") return "pouze čtení";
  return "nemá přístup";
}

function pravoKanalu(hodnota, kanal) {
  if (typeof hodnota === "string") return hodnota || "nic";
  if (hodnota && typeof hodnota === "object") return hodnota[kanal] || "nic";
  return "nic";
}

function souhrnPrav(prava, ucty) {
  const casti = [];
  (ucty || []).forEach((ucet) => {
    const hodnota = prava[ucet.ucet];
    const slozka = pravoKanalu(hodnota, "slozka");
    const ftp = pravoKanalu(hodnota, "ftp");
    const kusy = [];
    if (slozka !== "nic") kusy.push(t("složka") + " " + t(textPrava(slozka)));
    if (ftp !== "nic") kusy.push("FTP " + t(textPrava(ftp)));
    if (kusy.length) casti.push(ucet.ucet + " " + kusy.join(", "));
  });
  return casti.join("; ") || t("nikdo");
}

function otevriNovouSlozku(disky) {
  const nazev = el("input", { type: "text", placeholder: "Jméno složky" });
  const seznam = disky || [];
  const volba = seznam.length > 1 ? el("select") : null;
  if (volba) {
    seznam.forEach((disk) => {
      volba.append(el("option", {
        value: disk.klic,
        text: popisMista(disk)
      }));
    });
  }
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  const deti = [poleRadku("jméno:", nazev)];
  if (volba) deti.push(poleRadku("místo:", volba));
  deti.push(ulozit);
  otevriEdit("Nová složka", el("div", {}, deti));
  pripravUlozeni(
    () => api("/api/slozky", { nazev: nazev.value, disk: volba ? volba.value : ((seznam[0] && seznam[0].klic) || "") }),
    () => nazev.value.trim() !== ""
  );
}

function otevriSlozku(nazev, prava, ucty) {
  const volby = (ucty || []).map((ucet) => {
    const hodnota = prava[ucet.ucet];
    const slozka = volbaPrava(pravoKanalu(hodnota, "slozka"));
    const ftp = volbaPrava(pravoKanalu(hodnota, "ftp"));
    return {
      ucet: ucet.ucet,
      slozka,
      ftp,
      blok: el("div", {}, [
        el("h3", { text: ucet.ucet }),
        poleRadku("sdílená složka:", slozka),
        poleRadku("FTP:", ftp)
      ])
    };
  });
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  const smazat = el("button", { type: "button", className: "nebezpeci", textContent: "Smazat složku" });
  const varovani = el("p", {
    class: "poznamka skryte",
    text: "Smazáním složky " + nazev + " zmizí všechna data uvnitř. Složka se nedá vrátit."
  });
  const potvrdit = el("button", { type: "button", className: "nebezpeci skryte", textContent: "Smazat i s daty" });
  function mapaPrav() {
    const mapa = {};
    volby.forEach((polozka) => {
      mapa[polozka.ucet] = { slozka: polozka.slozka.value, ftp: polozka.ftp.value };
    });
    return mapa;
  }
  ulozit.addEventListener("click", () => odejitSUlozenim());
  smazat.addEventListener("click", () => {
    varovani.classList.remove("skryte");
    potvrdit.classList.remove("skryte");
    smazat.disabled = true;
  });
  potvrdit.addEventListener("click", () => odejitSUlozenim(() => api("/api/slozky/smazat", { nazev })));
  otevriEdit("Složka " + nazev, el("div", {}, [
    el("p", { class: "poznamka", text: "U jednoho účtu se sdílená složka a FTP nastavují zvlášť." }),
    ...volby.map((polozka) => polozka.blok),
    el("div", { class: "akce" }, [ulozit, smazat]),
    varovani,
    potvrdit
  ]), { ulozitPriZavreni: false });
  const puvodniPrava = volby.map((polozka) => ({ slozka: polozka.slozka.value, ftp: polozka.ftp.value }));
  pripravUlozeni(
    () => api("/api/slozky/prava", { nazev, prava: mapaPrav() }),
    () => volby.some((polozka, poradi) => polozka.slozka.value !== puvodniPrava[poradi].slozka || polozka.ftp.value !== puvodniPrava[poradi].ftp)
  );
}

async function nactiSlozky() {
  const [data, ucty] = await Promise.all([api("/api/slozky"), api("/api/uzivatele")]);
  const casti = [];
  if (!data.svazek) {
    casti.push(el("p", { class: "poznamka na-sirku", text: "Nejdřív v Diskách založ svazek." }));
  }
  const diskySlozek = data.disky || [];
  const vicDisku = diskySlozek.length > 1;
  const nazevDisku = (klic) => {
    const nalezeny = diskySlozek.find((disk) => disk.klic === (klic || "hlavni"));
    return popisMista(nalezeny);
  };
  const telo = el("tbody");
  Object.entries(data.slozky || {}).forEach(([nazev, zaznam]) => {
    const prava = (zaznam && zaznam.prava) || {};
    const bunky = [el("td", { text: nazev })];
    if (vicDisku) bunky.push(el("td", { text: nazevDisku(zaznam && zaznam.disk) }));
    bunky.push(el("td", { text: souhrnPrav(prava, ucty.ucty) }));
    bunky.push(el("td", {}, [tlacitkoUpravit(() => otevriSlozku(nazev, prava, ucty.ucty))]));
    telo.append(el("tr", {}, bunky));
  });
  const hlavicka = [el("th", { text: "Složka" })];
  if (vicDisku) hlavicka.push(el("th", { text: "Místo" }));
  hlavicka.push(el("th", { text: "Přístup" }), el("th", { text: "" }));
  const tabulka = el("table", { class: "prehled" });
  tabulka.append(el("thead", {}, [el("tr", {}, hlavicka)]), telo);
  casti.push(el("div", { class: "blok na-sirku" }, [tabulka]));
  if (data.svazek) {
    const pridat = el("button", { type: "button", className: "male", textContent: "Přidat" });
    pridat.addEventListener("click", () => otevriNovouSlozku(diskySlozek));
    casti.push(el("div", { class: "akce" }, [pridat]));
  }
  oknoTelo.replaceChildren(...casti);
}

function otevriZdrojCasu(data) {
  const zeServeru = el("input", { type: "radio", name: "zdroj-casu" });
  const rucne = el("input", { type: "radio", name: "zdroj-casu" });
  zeServeru.checked = !!data.ntp;
  rucne.checked = !data.ntp;
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  otevriEdit("Odkud čas", el("div", {}, [
    el("p", { class: "poznamka", text: "Buď čas bere server, nebo se nastaví ručně. Obojí najednou nejde." }),
    el("label", { class: "volba" }, [zeServeru, el("span", { text: "Ze serveru" })]),
    el("label", { class: "volba" }, [rucne, el("span", { text: "Ručně" })]),
    ulozit
  ]));
  pripravUlozeni(async () => {
    await api("/api/cas/zdroj", { ntp: zeServeru.checked });
    casZprava = "Uloženo. Nastavení zůstane i po restartu.";
  }, () => zeServeru.checked !== !!data.ntp);
}

function otevriServerCasu(data) {
  const volba = el("select");
  (data.servery || []).forEach((server) => volba.append(el("option", { value: server.id, text: server.nazev })));
  volba.append(el("option", { value: "vlastni", text: "Vlastní" }));
  volba.value = data.volba || "cesko";
  const adresa = el("input", { type: "text", value: data.volba === "vlastni" ? (data.server || "") : "", placeholder: "Adresa serveru" });
  function kresli() { adresa.classList.toggle("skryte", volba.value !== "vlastni"); }
  volba.addEventListener("change", kresli);
  kresli();
  const puvodniVolba = volba.value;
  const puvodniAdresa = adresa.value.trim();
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  otevriEdit("NTP server", el("div", {}, [
    el("p", { class: "poznamka", text: "Server se použije, když čas bere server. Ruční čas ho nepotřebuje." }),
    volba,
    adresa,
    ulozit
  ]));
  pripravUlozeni(async () => {
    await api("/api/cas/server", { volba: volba.value, adresa: adresa.value });
    casZprava = "Uloženo. Nastavení zůstane i po restartu.";
  }, () => volba.value !== puvodniVolba || (volba.value === "vlastni" && adresa.value.trim() !== puvodniAdresa));
}

function otevriRucniCas(data) {
  const datum = el("input", { type: "date", value: data.datum || "" });
  const hodina = el("input", { type: "time", value: data.hodina || "" });
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  otevriEdit("Ruční čas", el("div", {}, [
    el("p", { class: "poznamka", text: "Uložením se server vypne a platí tento čas. Po restartu zůstane." }),
    poleRadku("datum:", datum),
    poleRadku("hodina:", hodina),
    ulozit
  ]));
  pripravUlozeni(async () => {
    await api("/api/cas/rucne", { datum: datum.value, hodina: hodina.value });
    casZprava = "Uloženo. Čas je ruční a zůstane i po restartu.";
  }, () => datum.value !== (data.datum || "") || hodina.value !== (data.hodina || ""));
}

function otevriPasmo(data) {
  const pasmo = el("select");
  (data.pasma || []).forEach((nazev) => pasmo.append(el("option", { value: nazev, text: nazev })));
  if (data.pasmo) pasmo.value = data.pasmo;
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  otevriEdit("Časové pásmo", el("div", {}, [
    pasmo,
    ulozit
  ]));
  pripravUlozeni(async () => {
    await api("/api/cas/pasmo", { pasmo: pasmo.value });
    casZprava = "Uloženo. Pásmo zůstane i po restartu.";
  }, () => pasmo.value !== (data.pasmo || ""));
}

function ceskyCas(datum, hodina) {
  const text = String(datum || "").trim();
  const iso = text.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  const cas = /^\d{2}:\d{2}$/.test(hodina || "") ? hodina : "";
  if (iso) return Number(iso[3]) + ". " + Number(iso[2]) + ". " + iso[1] + (cas ? " " + cas : "");
  const hotovy = text.match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{2}:\d{2}))?$/);
  if (hotovy) return Number(hotovy[1]) + ". " + Number(hotovy[2]) + ". " + hotovy[3] + (hotovy[4] ? " " + hotovy[4] : "");
  return [text, cas].filter(Boolean).join(" ") || "—";
}

async function nactiCas() {
  const data = await api("/api/cas");
  const tabulka = el("table", { class: "prehled" });
  tabulka.append(el("thead", {}, [
    el("tr", {}, [el("th", { text: "Položka" }), el("th", { text: "Stav" }), el("th", { text: "" })])
  ]), el("tbody", {}, [
    el("tr", {}, [
      el("td", { text: "Teď" }),
      el("td", { text: ceskyCas(data.ted) }),
      el("td", { text: "" })
    ]),
    radekPrehledu("Odkud čas", data.ntp ? "ze serveru" : "ručně", () => otevriZdrojCasu(data)),
    radekPrehledu("NTP server", data.server_nazev, () => otevriServerCasu(data)),
    radekPrehledu("Ruční čas", ceskyCas(data.datum, data.hodina), () => otevriRucniCas(data)),
    radekPrehledu("Časové pásmo", data.pasmo, () => otevriPasmo(data))
  ]));
  const zprava = casZprava;
  casZprava = "";
  oknoTelo.replaceChildren(
    ...(zprava ? [el("p", { class: "poznamka na-sirku", text: zprava })] : []),
    el("div", { class: "blok na-sirku" }, [tabulka])
  );
}

function odstavecSMailem(text) {
  const mail = "grossmann@7ruzi.cz";
  const odstavec = el("p", { class: "poznamka" });
  String(t(text)).split(mail).forEach((kus, poradi, kusy) => {
    if (kus) odstavec.append(document.createTextNode(kus));
    if (poradi < kusy.length - 1) {
      const tucne = document.createElement("strong");
      tucne.textContent = mail;
      odstavec.append(tucne);
    }
  });
  return odstavec;
}

async function nactiDar() {
  const data = await api("/api/dar");
  oknoTelo.replaceChildren(el("div", { class: "na-sirku" },
    (data.vety || []).map((veta) => odstavecSMailem(veta))
  ));
  pripravUlozeni(null);
}

async function pockejNaNovouVerzi(cil) {
  let videlMezeru = false;
  for (let krok = 0; krok < 40; krok += 1) {
    try {
      const stav = await api("/api/stav");
      if (stav && stav.ok && cil && stav.verze === cil && (videlMezeru || krok > 3)) return true;
      if (stav && stav.ok && !cil && videlMezeru) return true;
      if (stav && stav.ok && cil && stav.verze !== cil) videlMezeru = true;
    } catch (chyba) {
      videlMezeru = true;
    }
    await new Promise((konec) => setTimeout(konec, 1000));
  }
  return false;
}

async function nactiAktualizace() {
  const data = await api("/api/aktualizace");
  const deti = (data.vety || []).map((veta) => el("p", { class: "poznamka", text: veta }));
  if (data.lze) {
    const tlacitko = el("button", { type: "button", className: "male", textContent: "Aktualizovat" });
    tlacitko.addEventListener("click", async () => {
      tlacitko.disabled = true;
      ukazOknoHlaseni("Aktualizuji…");
      try {
        await api("/api/aktualizace", {});
        ukazOknoHlaseni("PISM se obnovuje. Stránka se načte znovu a budeš se muset přihlásit.");
        const hotovo = await pockejNaNovouVerzi(data.nova || "");
        if (!hotovo) {
          tlacitko.disabled = false;
          ukazOknoHlaseni("Aktualizace se nedokončila. Obnov stránku.");
          return;
        }
        sessionStorage.setItem("pism-po-aktualizaci", "1");
        location.reload();
      } catch (chyba) {
        tlacitko.disabled = false;
        ukazOknoHlaseni(chyba.message);
      }
    });
    deti.push(tlacitko);
  }
  oknoTelo.replaceChildren(el("div", { class: "na-sirku" }, deti));
  pripravUlozeni(null);
}

function procentaVetraku() {
  const volby = [];
  for (let cislo = 0; cislo <= 100; cislo += 10) volby.push(cislo);
  return volby;
}

async function nactiVetrak() {
  const data = await api("/api/vetrak");
  const pin = el("select");
  (data.piny || []).forEach((cislo) => pin.append(el("option", { value: String(cislo), text: "Pin " + cislo })));
  pin.value = String(data.pin || 8);
  const rucne = el("input", { type: "radio", name: "rezim-vetraku" });
  const krivka = el("input", { type: "radio", name: "rezim-vetraku" });
  rucne.checked = data.rezim === "rucne";
  krivka.checked = data.rezim !== "rucne";
  const procent = el("select");
  procentaVetraku().forEach((cislo) => procent.append(el("option", { value: String(cislo), text: cislo + " %" })));
  procent.value = String(data.procent || 0);
  const kroky = el("div", { class: "vetrak-krivka" });
  function pridejKrok(krok) {
    const teplota = el("input", { type: "number", min: "20", max: "90", value: String((krok && krok.teplota) || 40) });
    const vykon = el("select");
    (data.vykony_krivky || procentaVetraku()).forEach((cislo) => vykon.append(el("option", { value: String(cislo), text: cislo + " %" })));
    vykon.value = String((krok && krok.procent) || 0);
    const smaz = el("button", { type: "button", className: "male", textContent: "Odebrat stupeň" });
    const radek = el("div", { class: "rada" }, [
      el("span", { text: "Od" }),
      teplota,
      el("span", { text: "°C" }),
      vykon,
      smaz
    ]);
    smaz.addEventListener("click", () => radek.remove());
    kroky.append(radek);
  }
  (data.krivka || []).forEach(pridejKrok);
  const pridat = el("button", { type: "button", className: "male", textContent: "Přidat stupeň" });
  pridat.addEventListener("click", () => pridejKrok({ teplota: 40, procent: 70 }));
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", async () => {
    ukazOknoHlaseni("");
    const novaKrivka = [];
    kroky.querySelectorAll(".rada").forEach((radek) => {
      const pole = radek.querySelectorAll("input, select");
      novaKrivka.push({ teplota: Number(pole[0].value), procent: Number(pole[1].value) });
    });
    try {
      await api("/api/vetrak", {
        pin: Number(pin.value),
        rezim: rucne.checked ? "rucne" : "krivka",
        procent: Number(procent.value),
        krivka: novaKrivka
      });
      await nactiVetrak();
    } catch (chyba) {
      ukazOknoHlaseni(chyba.message);
    }
  });
  const stav = [];
  if (data.teplota) stav.push(pole("Teplota", data.teplota + " °C"));
  stav.push(pole("Teď", (data.ted || 0) + " %"));
  oknoTelo.replaceChildren(
    el("div", { class: "na-sirku" }, [
      ...stav,
      el("p", { class: "poznamka", text: "Pin je číslo na liště Raspberry Pi. Ovládání větráku patří na pin, který k němu vede." }),
      el("label", { class: "pole" }, [el("span", { text: "Pin" }), pin]),
      el("label", { class: "volba" }, [rucne, el("span", { text: "Ručně" })]),
      el("label", { class: "pole" }, [el("span", { text: "Otáčky" }), procent]),
      el("label", { class: "volba" }, [krivka, el("span", { text: "Podle křivky" })]),
      el("p", { class: "poznamka", text: "Křivka říká, od jaké teploty mají platit které otáčky. Při chladnutí otáčky klesnou o pět stupňů níž." }),
      kroky,
      el("div", { class: "akce" }, [pridat, ulozit])
    ])
  );
}

async function nactiSystem() {
  const data = await api("/api/system");
  oknoTelo.replaceChildren(
    pole("Jméno", data.jmeno),
    pole("Verze PISM", data.verze),
    pole("Zařízení", data.model),
    pole("Systém", data.system || "nejde zjistit"),
    pole("Jádro", data.jadro || "nejde zjistit"),
    pole("Python", data.python || "nejde zjistit"),
    pole("Čas", data.cas),
    pole("Běží", data.beh),
    pole("Teplota", data.teplota),
    pole("Paměť", data.pamet),
    pole("Větrák", data.vetrak || "Na tomto zařízení není dostupné."),
    el("div", { class: "blok na-sirku" }, [
      el("h3", { text: "Záloha konfigurace" }),
      radekFormulare([
        tlacitkoAkce("Stáhnout zálohu", () => otevriZalohu(false)),
        tlacitkoAkce("Obnovit konfiguraci", () => otevriZalohu(true))
      ])
    ])
  );
}

function otevriZalohu(obnova) {
  const nazev = obnova ? "Obnovit konfiguraci" : "Stáhnout zálohu";
  const soubor = el("input", { type: "file", accept: ".pism" });
  const klic = el("input", { type: "password", autocomplete: obnova ? "off" : "new-password", maxLength: 1024 });
  const znovu = el("input", { type: "password", autocomplete: "new-password", maxLength: 1024 });
  const potvrzeni = el("input", { type: "checkbox" });
  const deti = obnova ? [
    el("p", { class: "poznamka", text: "Obnova nahradí nastavení a účty. Uživatelská data na datových discích nezmění." }),
    el("label", { class: "pole" }, [el("span", { text: "Soubor zálohy" }), soubor])
  ] : [
    el("p", { class: "poznamka", text: "Záloha obsahuje nastavení a účty, ne soubory z datových disků. Bez hesla ji neobnovíš." }),
    el("p", { class: "poznamka", text: "Heslo k záloze musí mít alespoň 12 znaků." })
  ];
  deti.push(el("label", { class: "pole" }, [el("span", { text: "Heslo k záloze" }), poleHesla(klic)]));
  if (obnova) {
    deti.push(el("label", { class: "poznamka" }, [potvrzeni, el("span", { text: " Potvrzuji nahrazení konfigurace." })]));
  } else {
    deti.push(el("label", { class: "pole" }, [el("span", { text: "Heslo k záloze znovu" }), poleHesla(znovu)]));
  }
  const proved = tlacitkoAkce(nazev, async () => {
    const vybrany = soubor.files[0];
    if (!klic.value || (obnova ? !vybrany || !potvrzeni.checked : [...klic.value].length < 12 || klic.value !== znovu.value)) return;
    if (obnova && vybrany.size > 2_000_000) {
      ukazEditHlaseni("Soubor zálohy je příliš velký.");
      return;
    }
    cekaNaUlozeni = true;
    [proved, klic, znovu, soubor, potvrzeni, editZavrit].forEach((uzel) => { uzel.disabled = true; });
    ukazEditHlaseni(obnova ? "Obnovuji konfiguraci…" : "Připravuji zálohu…");
    try {
      if (obnova) {
        const data = await api("/api/zaloha/obnovit", { soubor: await vybrany.text(), heslo: klic.value, potvrzeno: true });
        cekaNaUlozeni = false;
        zavriEdit();
        ucetVstup.value = "";
        pouzijJazyk(data.jazyk);
        await nacti();
        ukazHlaseni("Konfigurace byla obnovena. Přihlas se původním účtem a heslem a restartuj zařízení.");
      } else {
        const data = await api("/api/zaloha/stahnout", { heslo: klic.value, jazyk });
        const url = URL.createObjectURL(new Blob([data.soubor], { type: "application/octet-stream" }));
        const odkaz = el("a", { href: url, download: "pism-konfigurace-" + new Date().toISOString().slice(0, 10) + ".pism" });
        document.body.append(odkaz);
        odkaz.click();
        odkaz.remove();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        klic.value = znovu.value = "";
        ukazEditHlaseni("Záloha byla připravena ke stažení.");
      }
    } catch (chyba) {
      ukazEditHlaseni(chyba.message);
    } finally {
      cekaNaUlozeni = false;
      [klic, znovu, soubor, potvrzeni, editZavrit].forEach((uzel) => { uzel.disabled = false; });
      kontrola();
    }
  });
  function kontrola() {
    proved.disabled = cekaNaUlozeni || !klic.value ||
      (obnova ? !soubor.files.length || !potvrzeni.checked : [...klic.value].length < 12 || klic.value !== znovu.value);
  }
  [soubor, potvrzeni].forEach((uzel) => uzel.addEventListener("change", kontrola));
  [klic, znovu].forEach((uzel) => uzel.addEventListener("input", kontrola));
  kontrola();
  deti.push(el("div", { class: "akce" }, [proved]));
  otevriEdit(nazev, el("div", {}, deti), { ulozitPriZavreni: false });
  pripravUlozeni(null);
  (obnova ? soubor : klic).focus();
}

function vypisLicence(text) {
  const obsah = el("div", { class: "napoveda-licence" });
  let seznam = null;
  for (const radek of text.split("\n")) {
    let uzel;
    if (radek.startsWith("- ")) {
      if (!seznam) {
        seznam = el("ul");
        obsah.append(seznam);
      }
      uzel = el("li");
      uzel.textContent = radek.slice(2);
      seznam.append(uzel);
      continue;
    }
    seznam = null;
    if (!radek.trim()) continue;
    if (radek === "---") {
      obsah.append(el("hr"));
      continue;
    }
    const nadpis = radek.match(/^(#{1,2}) (.+)$/);
    const tucne = radek.match(/^\*\*(.+)\*\*$/);
    uzel = el(nadpis ? (nadpis[1].length === 1 ? "h3" : "h4") : "p");
    const cil = tucne ? uzel.appendChild(el("strong")) : uzel;
    // Text licence se nesmí měnit překladovým slovníkem rozhraní.
    cil.textContent = nadpis ? nadpis[2] : tucne ? tucne[1] : radek;
    obsah.append(uzel);
  }
  return obsah;
}

function nactiNapovedu(vychozi = "", vybrana = vychozi) {
  oknoTelo.replaceChildren(el("p", { class: "poznamka na-sirku", text: "Načítám…" }));
  return api("/api/napoveda").then((data) => {
    if (okno.classList.contains("skryte") || okno.dataset.nazev !== "Nápověda") return;
    const casti = data.casti || [];
    const seznam = el("div", { class: "napoveda-seznam" });
    const vypis = el("div", { class: "napoveda-vypis" });
    function ukaz(poradi) {
      seznam.querySelectorAll("button").forEach((tlacitko, index) => {
        tlacitko.classList.toggle("vybrano", index === poradi);
      });
      const cast = casti[poradi] || {};
      if (otevrenaPolozka?.id === "napoveda") otevrenaPolozka.vybranaKapitola = cast.nazev;
      if (cast.licence) {
        const text = cast.licence[jazyk];
        const odkaz = el("a", {
          text: "Plné znění licence na GitHubu",
          href: "https://github.com/grosiln/pism/blob/main/GrosiStudia%20License",
          target: "_blank",
          rel: "noopener noreferrer"
        });
        vypis.replaceChildren(
          text ? vypisLicence(text) : el("h3", { text: cast.nazev }),
          el("p", { class: "poznamka" }, [odkaz])
        );
        return;
      }
      const odstavce = cast.odstavce || [];
      vypis.replaceChildren(
        el("h3", { text: cast.nazev || "" }),
        ...odstavce.map((veta) => el("p", { class: "poznamka", text: veta })),
        ...(vychozi === "Disky" && cast.nazev === "Disky" ? [
          tlacitkoAkce("Pokračovat do správy disků", () => otevri({ id: "disky", nazev: "Disky" }))
        ] : [])
      );
    }
    casti.forEach((cast, poradi) => {
      const tlacitko = el("button", { type: "button", textContent: cast.nazev });
      tlacitko.addEventListener("click", () => ukaz(poradi));
      seznam.append(tlacitko);
    });
    oknoTelo.replaceChildren(el("div", { class: "napoveda na-sirku" }, [seznam, vypis]));
    if (casti.length) ukaz(Math.max(0, casti.findIndex((cast) => cast.nazev === vybrana)));
  }).catch((chyba) => {
    if (okno.classList.contains("skryte") || okno.dataset.nazev !== "Nápověda") return;
    oknoTelo.replaceChildren();
    ukazOknoHlaseni(chyba.message);
  });
}

function otevriSluzbu(sluzba) {
  const zap = el("input", { type: "radio", name: "stav-sluzby" });
  const vyp = el("input", { type: "radio", name: "stav-sluzby" });
  zap.checked = !!sluzba.zapnuto;
  vyp.checked = !sluzba.zapnuto;
  const ulozit = el("button", { type: "button", className: "male", textContent: "Potvrdit a uložit" });
  ulozit.addEventListener("click", () => odejitSUlozenim());
  otevriEdit(sluzba.nazev, el("div", {}, [
    udaj("stav:", sluzba.stav),
    udaj("port:", String(sluzba.port)),
    el("div", { class: "volby" }, [
      el("label", { class: "volba" }, [zap, el("span", { text: "Zapnout" })]),
      el("label", { class: "volba" }, [vyp, el("span", { text: "Vypnout" })])
    ]),
    el("p", { class: "poznamka", text: sluzba.poznamka || "" }),
    ulozit
  ]), { ulozitPriZavreni: sluzba.id !== "ftp" });
  const puvodniSluzba = !!sluzba.zapnuto;
  pripravUlozeni(
    () => api("/api/sluzby", { id: sluzba.id, zapnuto: zap.checked }),
    () => zap.checked !== puvodniSluzba
  );
}

async function nactiSluzby() {
  const data = await api("/api/sluzby");
  const telo = el("tbody");
  (data.polozky || []).forEach((sluzba) => {
    telo.append(el("tr", {}, [
      el("td", { text: sluzba.nazev }),
      el("td", { text: sluzba.stav }),
      el("td", { text: String(sluzba.port) }),
      el("td", {}, [tlacitkoUpravit(() => otevriSluzbu(sluzba))])
    ]));
  });
  const tabulka = el("table", { class: "prehled" });
  tabulka.append(el("thead", {}, [
    el("tr", {}, [
      el("th", { text: "Služba" }),
      el("th", { text: "Stav" }),
      el("th", { text: "Port" }),
      el("th", { text: "" })
    ])
  ]), telo);
  oknoTelo.replaceChildren(el("div", { class: "blok na-sirku" }, [tabulka]));
}

async function otevri(polozka) {
  if (cekaNaUlozeni) return;
  zastavMereni();
  pripravUlozeni(null);
  zavriEdit();
  otevrenaPolozka = polozka;
  const nactiPanel = polozka.id === "napoveda" ? () => nactiNapovedu(polozka.kapitola, polozka.vybranaKapitola)
    : panely[polozka.id] || nactiSystem;
  obnovitSekci = nactiPanel;
  okno.dataset.nazev = polozka.nazev;
  oknoNazev.textContent = t(polozka.nazev);
  ukazOknoHlaseni("");
  oknoTelo.replaceChildren(el("p", { class: "poznamka na-sirku", text: "Načítám…" }));
  okno.classList.remove("skryte");
  try {
    await nactiPanel();
  } catch (chyba) {
    oknoTelo.replaceChildren();
    ukazOknoHlaseni(chyba.message);
  }
}

function doporucNapoveduDisku(polozka) {
  otevriEdit("Disky", el("div", {}, [
    el("p", { class: "poznamka", text: "Než začneš pracovat s disky, doporučujeme přečíst si nápovědu." }),
    el("div", { class: "akce" }, [
      tlacitkoAkce("Otevřít nápovědu k diskům", () => otevri({ id: "napoveda", nazev: "Nápověda", kapitola: "Disky" })),
      tlacitkoAkce("Pokračovat do správy disků", () => otevri(polozka))
    ])
  ]), { male: true });
  pripravUlozeni(null);
}

let prehledBeh = 0;

function textDiskuPrehledu(disk) {
  if (disk.poznamka && !disk.volno && !disk.smart && !(disk.smart_radky || []).length) return [disk.poznamka];
  const casti = [];
  if (disk.volno) casti.push("volno " + disk.volno);
  if (disk.poznamka) casti.push(disk.poznamka);
  if (disk.skladani_rychlost) casti.push("Rychlost " + disk.skladani_rychlost + ".");
  if (disk.skladani_zbyva) casti.push("Zbývá " + disk.skladani_zbyva + ".");
  if ((disk.smart_radky || []).length) {
    disk.smart_radky.forEach((radek) => casti.push(radek));
  } else if (disk.smart) {
    casti.push(disk.smart_cele ? disk.smart : (disk.smart === "nejde přečíst" ? "SMART nejde přečíst" : "SMART " + disk.smart));
  }
  return casti.length ? casti : ["—"];
}

function radekPrehleduPlochy(nazev, hodnota) {
  const hodnoty = Array.isArray(hodnota) ? hodnota : [hodnota || "—"];
  return el("p", { class: "prehled-radek" }, [
    el("span", { class: "prehled-nazev", text: nazev }),
    ...hodnoty.map((text) => el("span", { text: text || "—" }))
  ]);
}

let prehledCasovac = 0;
let prehledMereniBezi = false;
let prehledSkladaniCasovac = 0;

function zastavObnovuPrehledu() {
  if (prehledSkladaniCasovac) {
    clearTimeout(prehledSkladaniCasovac);
    prehledSkladaniCasovac = 0;
  }
}

function textPrenosu(data) {
  return "čtení " + (data.cteni || "0") + " · zápis " + (data.zapis || "0");
}

function textTeploty(data) {
  return data.teplota || "nejde zjistit";
}

function plochaJeVolna() {
  return !plocha.classList.contains("skryte")
    && okno.classList.contains("skryte")
    && edit.classList.contains("skryte");
}

function zastavMereni() {
  if (prehledCasovac) {
    clearInterval(prehledCasovac);
    prehledCasovac = 0;
  }
  zastavObnovuPrehledu();
}

function spustMereni() {
  zastavMereni();
  if (!plochaJeVolna()) return;
  prehledCasovac = setInterval(() => {
    if (!plochaJeVolna()) {
      zastavMereni();
      return;
    }
    if (prehledMereniBezi) return;
    prehledMereniBezi = true;
    api("/api/prehled/rychlost").then((data) => {
      if (!plochaJeVolna()) return;
      const prenos = document.querySelector("#prehled-prenos");
      const teplota = document.querySelector("#prehled-teplota");
      if (prenos) prenos.textContent = t(textPrenosu(data));
      if (teplota) teplota.textContent = t(textTeploty(data));
    }).catch(() => {}).finally(() => {
      prehledMereniBezi = false;
    });
  }, 2000);
}

async function nactiPrehled() {
  const box = document.querySelector("#prehled");
  if (!box) return;
  const beh = ++prehledBeh;
  if (!box.childElementCount) box.textContent = t("Načítám…");
  try {
    const data = await api("/api/prehled");
    if (beh !== prehledBeh || plocha.classList.contains("skryte")) return;
    const sitni = [data.adresa, data.spojeni].filter(Boolean).join(" · ");
    const radky = [
      el("h2", { class: "prehled-nadpis", text: "Přehled" }),
      radekPrehleduPlochy("Název", data.jmeno),
      radekPrehleduPlochy("Síť", sitni),
      el("p", { class: "prehled-radek" }, [
        el("span", { class: "prehled-nazev", text: "Přenos" }),
        el("span", { id: "prehled-prenos", text: textPrenosu(data) })
      ]),
      radekPrehleduPlochy("Běží", data.beh),
      el("p", { class: "prehled-radek" }, [
        el("span", { class: "prehled-nazev", text: "Procesor" }),
        el("span", { id: "prehled-teplota", text: textTeploty(data) })
      ]),
      radekPrehleduPlochy("Systémová karta", data.karta ? "volno " + data.karta : "—")
    ];
    (data.disky || []).forEach((disk) => radky.push(radekPrehleduPlochy(disk.nazev, textDiskuPrehledu(disk))));
    box.replaceChildren(...radky);
    spustMereni();
    zastavObnovuPrehledu();
    if ((data.disky || []).some((disk) => disk.skladani) && plochaJeVolna()) {
      prehledSkladaniCasovac = setTimeout(() => {
        nactiPrehled().catch(() => {});
      }, 3000);
    }
  } catch (chyba) {
    if (beh !== prehledBeh) return;
    box.textContent = t(chyba.message || "Přehled teď nejde načíst.");
  }
}

function ukazZnacku(znacka) {
  const uzel = document.querySelector("#znacka");
  if (uzel && znacka) uzel.textContent = znacka;
}

function ukazPlochu(ucet, polozky, spravce, verze, vystaveno) {
  vstup.classList.add("skryte");
  plocha.classList.remove("skryte");
  document.querySelector("#verze").textContent = verze ? t("verze " + verze) : "";
  document.querySelector("#vystaveno").textContent = vystaveno || "";
  kdo.textContent = ucet;
  bezSpravy.classList.toggle("skryte", !!spravce);
  document.querySelectorAll(".jen-spravce").forEach((uzel) => uzel.classList.toggle("skryte", !spravce));
  document.querySelector("#napajeni-menu").classList.add("skryte");
  nactiPrehled();
  ikony.replaceChildren();
  polozky.forEach((polozka) => {
    const tlacitko = document.createElement("button");
    tlacitko.type = "button";
    tlacitko.className = polozka.id === "dar"
      ? "ikona ikona-vetsi"
      : (polozka.id === "aktualizace" ? "ikona ikona-aktualizace" : (polozka.id === "studio" ? "ikona ikona-studio" : "ikona"));
    const tvar = document.createElement("span");
    tvar.className = "ikona-tvar";
    tvar.innerHTML = tvary[polozka.id] || "";
    const nazev = document.createElement("span");
    nazev.className = "ikona-nazev";
    nazev.textContent = t(polozka.nazev);
    tlacitko.append(tvar, nazev);
    tlacitko.addEventListener("click", () => {
      if (polozka.id === "studio") {
        window.open("https://7ruzi.cz/grosistudio", "_blank", "noopener,noreferrer,width=1200,height=800");
        return;
      }
      if (polozka.id === "disky") doporucNapoveduDisku(polozka);
      else otevri(polozka);
    });
    ikony.append(tlacitko);
  });
}

async function nacti() {
  if (sessionStorage.getItem("pism-po-aktualizaci")) {
    sessionStorage.removeItem("pism-po-aktualizaci");
    try {
      await api("/api/odhlaseni", {});
    } catch (chyba) {
      /* Odhlášení doběhne po načtení. */
    }
  }
  odeslat.disabled = true;
  let stav;
  try {
    stav = await api("/api/stav");
  } catch (chyba) {
    ukazVstup(false);
    ukazHlaseni(chyba.message);
    odeslat.disabled = false;
    return;
  }
  ukazZnacku(stav.znacka);
  udajeStroje = {
    jmeno: stav.jmeno || "",
    adresa: stav.adresa || "",
    rezim: stav.rezim || ""
  };
  if (!stav.prihlasen) {
    ukazVstup(false);
    odeslat.disabled = false;
    return false;
  }
  if (stav.zmenit_heslo) {
    ukazVstup(true, stav.pravidla_hesla);
    return false;
  }
  if (!stav.spravce) {
    ukazPlochu(stav.ucet, [], false, stav.verze, stav.vystaveno);
    odeslat.disabled = false;
    return false;
  }
  try {
    const plochaOdpoved = await api("/api/plocha");
    ukazPlochu(stav.ucet, plochaOdpoved.polozky || [], true, stav.verze, stav.vystaveno);
  } catch (chyba) {
    ukazVstup(false);
    ukazHlaseni(chyba.message || "PISM teď neodpovídá.");
    odeslat.disabled = false;
  }
  return false;
}

formular.addEventListener("submit", async (udalost) => {
  udalost.preventDefault();
  const meniHeslo = zmenaHesla;
  if (meniHeslo && !aktualizujKontroluHesla()) return;
  ukazHlaseni("");
  if (!zmenaHesla && !ucetVstup.value.trim()) {
    ukazHlaseni("Napiš účet.");
    return;
  }
  const adresa = zmenaHesla ? "/api/heslo" : "/api/prihlaseni";
  const telo = zmenaHesla
    ? { heslo: heslo.value, znovu: znovu.value }
    : { ucet: ucetVstup.value.trim(), heslo: heslo.value };
  if (meniHeslo) {
    ukladamPrvniHeslo = true;
    odeslat.disabled = true;
  }
  let data;
  try {
    data = await api(adresa, telo);
  } catch (chyba) {
    if (meniHeslo) ukladamPrvniHeslo = false;
    if (meniHeslo) aktualizujKontroluHesla();
    ukazHlaseni(chyba.message);
    return;
  }
  if (meniHeslo) ukladamPrvniHeslo = false;
  await nacti();
  if (data.dar) otevri({ id: "dar", nazev: "Děkuji" });
});

function zavriNabidkuJazyka() {
  document.querySelectorAll(".jazyk-menu").forEach((menu) => menu.classList.add("skryte"));
  document.querySelectorAll(".jazyk-tlacitko").forEach((tlacitko) => {
    tlacitko.classList.remove("otevrene");
    tlacitko.setAttribute("aria-expanded", "false");
  });
}

function prelozPevne() {
  document.querySelectorAll("[data-cs]").forEach((uzel) => {
    uzel.textContent = t(uzel.getAttribute("data-cs"));
  });
  const napajeniTlacitko = document.querySelector("#napajeni");
  if (napajeniTlacitko) napajeniTlacitko.setAttribute("aria-label", t("Napájení"));
  const prehledBox = document.querySelector("#prehled");
  if (prehledBox) prehledBox.setAttribute("aria-label", t("Přehled"));
}

function nakresliJazyk() {
  const text = jazyk === "en" ? "language: English" : "jazyk: čeština";
  const druha = jazyk === "en" ? { kod: "cs", text: "čeština" } : { kod: "en", text: "English" };
  document.querySelectorAll(".jazyk-tlacitko").forEach((tlacitko) => {
    const sipka = document.createElement("span");
    sipka.className = "jazyk-sipka";
    sipka.setAttribute("aria-hidden", "true");
    tlacitko.replaceChildren(document.createTextNode(text), sipka);
  });
  document.querySelectorAll(".jazyk-menu").forEach((menu) => {
    menu.replaceChildren();
    const volba = document.createElement("button");
    volba.type = "button";
    volba.textContent = druha.text;
    volba.addEventListener("click", (udalost) => {
      udalost.stopPropagation();
      pouzijJazyk(druha.kod);
    });
    menu.append(volba);
  });
}

function pouzijJazyk(kod) {
  if (cekaNaUlozeni) return;
  if (kod !== "cs" && kod !== "en") return;
  zavriNabidkuJazyka();
  if (kod === jazyk) return;
  jazyk = kod;
  try {
    localStorage.setItem("pism-jazyk", jazyk);
  } catch (chyba) {
    /* Volba platí aspoň do zavření stránky. */
  }
  document.documentElement.lang = jazyk === "en" ? "en" : "cs";
  nakresliJazyk();
  prelozPevne();
  if (!vstup.classList.contains("skryte")) {
    nastavUkazani(heslo, hesloUkaz, heslo.type === "text");
    nastavUkazani(znovu, znovuUkaz, znovu.type === "text");
    ukazHlaseni("");
    prelozVstup();
    ukazStroj();
    return;
  }
  const polozka = !okno.classList.contains("skryte") ? otevrenaPolozka : null;
  zavriEdit();
  nacti().then(() => {
    if (polozka) otevri(polozka);
  });
}

function pripravJazyk() {
  document.querySelectorAll(".jazyk-tlacitko").forEach((tlacitko) => {
    tlacitko.setAttribute("aria-haspopup", "menu");
    tlacitko.setAttribute("aria-expanded", "false");
    tlacitko.addEventListener("click", (udalost) => {
      udalost.stopPropagation();
      const menu = tlacitko.parentElement.querySelector(".jazyk-menu");
      const bylo = menu.classList.contains("skryte");
      zavriNabidkuJazyka();
      document.querySelector("#napajeni-menu").classList.add("skryte");
      if (bylo) {
        menu.classList.remove("skryte");
        tlacitko.classList.add("otevrene");
        tlacitko.setAttribute("aria-expanded", "true");
      }
    });
  });
  nakresliJazyk();
  prelozPevne();
}

async function odhlasit() {
  document.querySelector("#napajeni-menu").classList.add("skryte");
  zavriNabidkuJazyka();
  const hlaseni = document.querySelector("#plocha-hlaseni");
  hlaseni.classList.add("skryte");
  try {
    await api("/api/odhlaseni", {});
  } catch (chyba) {
    if (plocha.classList.contains("skryte")) ukazHlaseni(chyba.message);
    else {
      hlaseni.textContent = t(chyba.message);
      hlaseni.classList.remove("skryte");
    }
    return;
  }
  await nacti();
}

document.querySelector("#odhlasit").addEventListener("click", odhlasit);
vstupOdhlasit.addEventListener("click", odhlasit);
vstupObnovit.addEventListener("click", () => otevriZalohu(true));
hesloUkaz.addEventListener("click", () => prepniUkazani(heslo, hesloUkaz));
znovuUkaz.addEventListener("click", () => prepniUkazani(znovu, znovuUkaz));
formular.addEventListener("input", aktualizujKontroluHesla);
formular.addEventListener("change", aktualizujKontroluHesla);
window.addEventListener("pageshow", aktualizujKontroluHesla);

document.querySelector("#napajeni").addEventListener("click", (udalost) => {
  udalost.stopPropagation();
  zavriNabidkuJazyka();
  document.querySelector("#napajeni-menu").classList.toggle("skryte");
});

document.addEventListener("click", () => {
  document.querySelector("#napajeni-menu").classList.add("skryte");
  zavriNabidkuJazyka();
});

function otevriNapajeni(restart) {
  document.querySelector("#napajeni-menu").classList.add("skryte");
  const potvrdit = el("button", {
    type: "button",
    className: "nebezpeci",
    textContent: restart ? "Potvrdit a restartovat" : "Potvrdit a vypnout"
  });
  potvrdit.addEventListener("click", async () => {
    potvrdit.disabled = true;
    ukazEditHlaseni("");
    try {
      await api(restart ? "/api/system/restart" : "/api/system/vypnout", {});
      editTelo.replaceChildren(el("p", {
        class: "poznamka",
        text: restart
          ? "Zařízení se restartuje. Za chvíli se sem vrať."
          : "Zařízení se vypíná. Naběhne, až ho znovu zapneš."
      }));
    } catch (chyba) {
      potvrdit.disabled = false;
      ukazEditHlaseni(chyba.message);
    }
  });
  otevriEdit(restart ? "Restartovat" : "Vypnout", el("div", {}, [
    el("p", {
      class: "poznamka",
      text: restart
        ? "Zařízení se na chvíli odpojí a pak zase naběhne. Nic se nemaže."
        : "Zařízení se vypne a zůstane stát, dokud ho nezapneš. Nic se nemaže."
    }),
    potvrdit
  ]));
  pripravUlozeni(null);
}

document.querySelector("#restartovat").addEventListener("click", () => otevriNapajeni(true));
document.querySelector("#vypnout").addEventListener("click", () => otevriNapajeni(false));

oknoZavrit.addEventListener("click", () => {
  if (cekaNaUlozeni) return;
  odejitZPrehledu();
});

editZavrit.addEventListener("click", zavriRozpracovanyEdit);

document.addEventListener("keydown", (udalost) => {
  if (udalost.key !== "Escape" || cekaNaUlozeni) return;
  if (document.querySelector(".jazyk-menu:not(.skryte)")) {
    zavriNabidkuJazyka();
    return;
  }
  const menu = document.querySelector("#napajeni-menu");
  if (!menu.classList.contains("skryte") && edit.classList.contains("skryte") && okno.classList.contains("skryte")) {
    menu.classList.add("skryte");
    return;
  }
  if (!edit.classList.contains("skryte")) zavriRozpracovanyEdit();
  else if (!okno.classList.contains("skryte")) odejitZPrehledu();
});

pripravJazyk();
nacti();
