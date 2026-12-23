# Fontes aprovadas — Tuts Tuts (Florianópolis e região)

Área coberta: Grande Florianópolis (Florianópolis, São José, Palhoça, Biguaçu, Governador Celso Ramos) + litoral de Camboriú e Balneário Camboriú.

Regras:
- Somente fontes aprovadas pelo Nabo entram na coleta (D10, D11). Sem crawling livre.
- Fatos escritos pelo Tuts Tuts. Nenhum texto copiado. Nenhuma imagem.
- Agenda Eletrônica é usada **apenas como conferência cruzada**; nunca como link de fonte principal.
- Blueticket via Firecrawl (`/v2/scrape`, chave em `.env`, baixo volume, sem VPN, só fatos).

---

## Nível 1 — Agregadores e tiqueteiras

| Fonte | URL | Método | Regra de filtro |
|---|---|---|---|
| **VibeIndex** | https://www.vibeindex.com.br/events/florianopolis-sc | HTTP direto (JSON-LD) | Manter apenas eletrônica; ignorar ingressos de estacionamento |
| **Pensa no Evento** | https://www.pensanoevento.com.br/sitemap.xml | HTTP direto (JSON-LD) | Manter apenas eletrônica na área coberta |
| **Blueticket** | Páginas de evento individuais | Firecrawl v2 (baixo volume) | Somente fatos, eventos eletrônicos |
| **Agenda Eletrônica** | https://agendaeletronica.com.br/sc/ | HTTP direto | **Conferência cruzada apenas** — linkar sempre o organizador/tiqueteira |

---

## Nível 2 — Clubes e casas aprovadas

### Sempre incluir (eletrônica como foco principal)

| Casa / Coletivo | Cidade | Instagram (API) | Fonte web / ingressos | Estilo predominante |
|---|---|---|---|---|
| **Greenvalley** | Camboriú | `@greenvalleybr` | https://greenvalleybr.com + Guichê Web | Techno, melodic, house |
| **Surreal Park** | Camboriú | `@surreal.park` | https://surreal.art.br + Ingresse | House, melodic, techno |
| **Terraza Music Park** | Florianópolis (Jurerê) | `@terrazamusicpark` | https://terrazamusicpark.com.br + Blueticket | House, tech house, techno |
| **Dhun Club** | São José (Barreiros) | `@dhunclub` | https://www.pensanoevento.com.br/locais/2261/dhun-club | Techno, tech house |
| **Conca Club** | Florianópolis (Centro) | `@concaclub` | https://www.pensanoevento.com.br/locais/519/conca-club | Tribal house, eletrônica |
| **E*Joy** | Florianópolis (Lagoa / Centro) | `@ejoybrasil` | https://www.blueticket.com.br/ejoy27 | Tribal house, circuit, house |
| **Bar do Deca** | Florianópolis (Praia Mole) | `@floripabardodeca` | https://linktr.ee/bardodeca.floripa | Tribal house, house (beach bar / sunset) |
| **BC in Trance** | Balneário Camboriú | `@bcintrance` | Outgo / Instagram | Psytrance |
| **SunTribe Produtora** | Florianópolis (Campeche) | `@suntribeprodutora` | https://uticket.com.br/suntribeprodutora | Psytrance, progressive |
| **Floripa In Trance** | Florianópolis | `@floripaintrance` | https://uticket.com.br/suntribeprodutora | Psytrance (Open Air / festas) |
| **TROOP Project** | Florianópolis | `@troopproject` | Sympla / Shotgun / Instagram | House, techno, disco |
| **Pista Clube** | Balneário Camboriú | `@pista.clube` | https://shotgun.live/en/venues/pista-clube | Minimal, house, techno (underground) |
| **Posh Club** | Florianópolis (Jurerê) | `@poshcluboficial` | https://poshclub.com.br/links + Blueticket | House (sazonal / temporada) |
| **Milk Club** | Florianópolis (Jurerê) | `@milkjurere` | https://beacons.ai/milkjurere + Ingresse | House, tech house |
| **Budah Tech** | Florianópolis (Praia Mole) | `@budahtech` | https://linktr.ee/budahtechbio | Tech house, minimal |
| **Safari Beach** | Governador Celso Ramos | `@safaribeachbrazil` | https://safaribeach.com.br + Blueticket | Eletrônica, house |
| **El Fortin Club** | Porto Belo | `@elfortinclub` | Instagram / Ingresse | Techno, tech house, house |
| **Warung Beach Club** | Itajaí / Tour | `@warungbeachclub` | https://warungclub.com.br | House, techno (edições especiais / tour em SC) |
| **ISLA Restaurante & Club** | Itajaí (Praia Brava) | `@islapraiabrava` | https://islapraiabrava.com.br/ | Progressive, melodic, house |

### Incluir apenas noites eletrônicas (programação mista — filtro automático no `coletar.py`)

| Casa | Cidade | Instagram (API) | Fonte principal | Notas |
|---|---|---|---|---|
| **P12 (Parador 12)** | Florianópolis (Jurerê) | `@p12jurere` | https://p12.ingresse.com | Filtrar sertanejo, pagode, funk |
| **Arena Opus** | São José | `@arenaopus` | https://www.arenaopus.com (Firecrawl) | Filtrar shows não eletrônicos |
| **Jivago Social Club** | Florianópolis (Centro) | `@jivagosocialclub` | https://linktr.ee/jivagosocialclub + Blueticket | Maioria pop; incluir quando for eletrônica |
| **Stage Music Park** | Florianópolis (Jurerê) | `@stagemusicparkoficial` | https://linktr.ee/stagemusicparkof + Blueticket | Grandes festivais e shows; filtrar não eletrônicos |
| **Bar DeRaiz** | Florianópolis (Lagoa) | `@barderaiz` | https://linktr.ee/barderaiz + Shotgun | Dias específicos de house, techno, UKG, DnB |
| **Galeria Lama** | Florianópolis (Centro) | `@galeria.lama` | https://www.galerialama.com.br | Espaço cultural; filtrar apenas noites de house/eletrônica |
| **Nidus Bar** | Florianópolis (Rio Tavares) | `@nidus.bar` | https://linktr.ee/nidusfloripa | Filtrar apenas sessões de house/eletrônica |
| **300 Cosmo Beach Club** | Florianópolis (Jurerê) | `@300jurere` | https://linktr.ee/300_jurere | Restaurante/beach club; filtrar gastronomia |
| **Acqua Jurerê** | Florianópolis (Jurerê) | `@acquajurere` | Instagram | Beach club; filtrar apenas programação eletrônica |
| **Hike Praia Brava** | Itajaí (Praia Brava) | `@hikebrava` | https://linktr.ee/hikebrava | Beach bar; filtrar apenas sunsets/noites eletrônicas |
| **TAJ Bar BC** | Balneário Camboriú | `@tajbc` | Instagram | Gastrobar; filtrar apenas noites/DJs de house/eletrônica |
| **UNDR Floripa** | Florianópolis | `@undrfloripa` | https://linktr.ee/undrfloripa | Maioria pop/funk/karaokê; incluir só se houver noite eletrônica |
| **Clássico da Mole** | Florianópolis (Praia Mole) | `@classicodamole` | Instagram | Bar/restaurante na areia; incluir noites/sunsets eletrônicos |
| **The Search House** | Florianópolis (Barra da Lagoa) | `@thesearchhouse` | Instagram | Surf house/bar; filtrar apenas sunsets e noites eletrônicas |
| **Vila dos Araçás** | Florianópolis (Lagoa) | `@viladosaracas` | Instagram | Espaço de eventos; filtrar casamentos e incluir festas eletrônicas |
| **The Forest / Belvedere BC** | Camboriú / BC | `@belvederebc` | Instagram | Grandes shows mistos; filtrar apenas eletrônica |

### Outras praças (prontas para expansão futura)

Perfis já verificados na API do Instagram fora da Grande Florianópolis / Camboriú:
- **Amazon Club** (`@amazonamazing`, Chapecó/SC — eletrônica)
- **Matahari Music Stage** (`@mataharimusicstage`, Indaial/SC — eletrônica)
- **UNDR Joinville** (`@undrjoinville`, Joinville/SC — underground)
- **Laroc Club** (`@larocclub`, Valinhos/SP)
- **Bigger Party** (`@biggerparty`, Rio de Janeiro / São Paulo)
- **D-Edge** (São Paulo / Rio — confirmar handle oficial)

### Em avaliação / sem API Business Discovery

Casas vistas nos agregadores ou online cujo Instagram não está acessível via Business Discovery (conta pessoal/creator ou handle alterado):
- **Café de La Musique Floripa** (Jurerê Internacional — https://cafedelamusique.com.br)
- **Ammo Beach** (Jurerê Internacional — https://ammobeach.com.br)
- **Hakkô Club** (Porto Belo), **Habbitat** (Praia Brava), **Guapo Fiesta**, **Divino**
