# Old World – suomennos

Suomenkielinen käännösmodi Mohawk Gamesin strategiapeliin [*Old World*](https://store.steampowered.com/app/597180/Old_World/) (peruspeli).

*Finnish translation mod for Old World (base game and DLCs). English summary at the end.*

## Tila

* Peruspelin ja kaikkien lisäosien tekstit käännetty: noin 38 800 tekstiriviä. Lisäosien käännös näkyy vain, jos omistat lisäosan.
* Nimet (kaupungit, joet, vuoret, kansat, henkilöt) taipuvat suomen 11 sijamuodossa, ja lauseet käyttävät oikeita sijamuotoja (*Ateenassa*, *Rooman kanssa*).
* Tutoriaali- ja historialliset skenaariot jäävät englanniksi, koska peli ei lataa käännösmodeja skenaarioissa.
* Käännös on tehty tekoälyavusteisesti (sanasto ja kielioppi käsin suunniteltu, massakäännös kielimalleilla, automaattiset tarkistukset ja korjauskierrokset). Tarinateksteissä voi olla kömpelöitä lauseita – palaute on tervetullutta.

## Asennus

1. Lataa tämä repo (*Code → Download ZIP*) tai pelkkä `Finnish`-kansio.
2. Kopioi `Finnish`-kansio pelin käyttäjäkansion **`Translations`**-kansioon (luo kansio, jos sitä ei ole):
   * **Windows:** `Documents\My Games\OldWorld\Translations\Finnish`
   * **macOS:** `~/Library/Application Support/OldWorld/Translations/Finnish`

   ⚠️ **Ei `Mods`-kansioon.** Peli tunnistaa käännösmodin kansion perusteella: `Mods`-kansiossa käännös näkyy kyllä modivalikossa, mutta kieli ei vaihdu eikä Suomi tule kielivalikkoon. Tarkista myös, ettei kansio jäänyt ZIPin purussa sisäkkäin: `ModInfo.xml`-tiedoston pitää olla suoraan `Translations\Finnish`-kansiossa (ei esim. `Translations\Finnish\Finnish`).
3. Käynnistä peli ja ota käännös käyttöön valikosta **Mods → Translations**. Jos kieli ei vaihdu itsestään, valitse kieleksi **Suomi** asetuksista.

Käännös toimii myös vanhoissa tallennuksissa.

## Palaute

Virheet ja kömpelöt käännökset: avaa [issue](../../issues) ja liitä mukaan kuvakaappaus tai tekstin pätkä.

## Sisältö

| Kansio | Sisältö |
|---|---|
| `Finnish/` | valmis modi (pelkät suomenkieliset tekstit) |
| `docs/` | [tyyliopas](docs/style-guide.md), [kielioppi ja taivutusmuodot](docs/grammar.md), [kääntäjän ohje](docs/translator-guide.md), [selvitys pelin kielimodeista](docs/research-language-mod.md), [suunnitelma](docs/plan.md) |
| `glossary/terms.tsv` | sanasto: noin 2 900 pelitermiä taivutusmuotoineen |
| `tools/` | Python-työkalut: tekstien poiminta, tarkistus, taivutusten generointi, modin rakennus |

Työkalut tarvitsevat pelin `Reference`-kansion (pelin asennuksesta) polkuun `source/Reference`; pelin tiedostoja ei jaeta tässä repossa.

## Lisenssi

* Käännös (`Finnish/`, `glossary/`, `docs/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
* Työkalut (`tools/`): MIT, ks. [LICENSE](LICENSE)

*Old World* on Mohawk Gamesin tavaramerkki. Tämä on epävirallinen fanikäännös.

---

## English

Unofficial Finnish translation of *Old World* (base game and all DLCs, ~38,800 strings) with full Finnish case inflection of names and terms. AI-assisted: hand-designed glossary and grammar, bulk translation by language models, automated lint and review passes. Install the `Finnish` folder into `<user folder>/OldWorld/Translations/` and pick **Suomi** in the options. Translation under CC BY 4.0, tools under MIT. Issues and corrections welcome.
