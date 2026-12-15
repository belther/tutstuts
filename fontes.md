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

| Casa | Cidade | Fonte principal | Estilo predominante |
|---|---|---|---|
| **Greenvalley** | Camboriú | https://greenvalleybr.com + Guichê Web | Techno, melodic, house |
| **Surreal Park** | Camboriú | https://surreal.art.br (Firecrawl) + Ingresse | House, melodic, techno |
| **Terraza Music Park** | Florianópolis (Jurerê) | https://terrazamusicpark.com.br + Blueticket | House, tech house, techno |
| **Dhun Club** | São José (Barreiros) | https://www.pensanoevento.com.br/locais/2261/dhun-club | Techno, tech house |
| **Conca Club** | Florianópolis (Centro) | https://www.pensanoevento.com.br/locais/519/conca-club | Tribal house, eletrônica |

### Incluir apenas noites eletrônicas (programação mista)

| Casa | Cidade | Fonte principal | Notas |
|---|---|---|---|
| **P12 (Parador 12)** | Florianópolis (Jurerê) | https://p12.ingresse.com | Filtrar sertanejo, pagode, funk |
| **Arena Opus** | São José | https://www.arenaopus.com (Firecrawl) | Filtrar shows não eletrônicos |
| **Jivago Social Club** | Florianópolis (Centro) | A definir (Pensa no Evento / Sympla) | Maioria pop; incluir quando for eletrônica (ou definir categoria pop na Iteração 2) |

### Em avaliação / descoberta assistida (vistos nos agregadores)

Casas encontradas nos agregadores que aguardam confirmação do Nabo para entrar na lista fixa:
- **Posh Club** (Jurerê Internacional — eletrônica/house, Blueticket)
- **Milk Club** (Jurerê Internacional — eletrônica/house, Pensa no Evento / Ingresse)
- **Safari Beach** (Governador Celso Ramos — eletrônica, Blueticket)
- **Under** (verificar nome/local exato em Florianópolis; Don Under Club no Pensa no Evento é em Blumenau — fora da área)
