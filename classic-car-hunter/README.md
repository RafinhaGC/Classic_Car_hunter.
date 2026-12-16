# Classic Car Hunter • Busca Nationwide e Leilões nos EUA

Plataforma web para pesquisa, triagem e análise de viabilidade de importação (EUA → Brasil) para veículos clássicos com **30 anos ou mais de fabricação**.

---

## Fontes Consultadas nos EUA (18 Portais e Casas de Leilão)

O motor de busca varre simultaneamente **8 marketplaces/classificados** e **10 casas de leilão** dos Estados Unidos no modo **Nationwide (todos os 50 estados)**:

### Marketplaces & Classificados (8 fontes)
| ID | Fonte | Domínio | Coleta Atual |
| :--- | :--- | :--- | :--- |
| `hemmings` | **Hemmings (Classifieds & Auctions)** | `hemmings.com` | Direta gratuita (JSON paginado + leilões) |
| `classiccom` | **Classic.com** | `classic.com` | Direta gratuita (multi-nomenclatura) |
| `classiccars` | **ClassicCars.com** | `classiccars.com` | Direta gratuita (até 4 páginas + slugs) |
| `autotrader` | **AutoTrader Classics** | `classics.autotrader.com` | Direta gratuita (`__PRELOADED_STATE__`) |
| `streetside` | **Streetside Classics** | `streetsideclassics.com` | Direta gratuita |
| `ebay` | **eBay Motors** | `ebay.com` | API Oficial (`EBAY_CLIENT_ID`/`SECRET`) ou Browser Remoto |
| `carscom` | **Cars.com** | `cars.com` | Protegida Cloudflare (Proxy / Browser Remoto) |
| `cargurus` | **CarGurus** | `cargurus.com` | Protegida Anti-Bot (Proxy / Browser Remoto) |

### Casas de Leilão (10 fontes)
| ID | Fonte | Domínio | Coleta Atual |
| :--- | :--- | :--- | :--- |
| `bringatrailer` | **Bring a Trailer (BaT)** | `bringatrailer.com` | Direta gratuita (JSON ao vivo `/auctions/`) |
| `hagerty` | **Hagerty Marketplace** | `hagerty.com` | Direta gratuita (API GraphQL oficial) |
| `bonhams` | **Bonhams Cars** | `cars.bonhams.com` | Direta gratuita (`search_json` lotes ativos) |
| `pcarmarket` | **PCarMarket** | `pcarmarket.com` | Direta gratuita (leilões ativos `/auction/`) |
| `carsandbids` | **Cars & Bids** | `carsandbids.com` | Requer Browser Remoto JS (`SCRAPER_RENDER_API_KEY`) |
| `mecum` | **Mecum Auctions** | `mecum.com` | Protegida Cloudflare (Proxy / Browser Remoto) |
| `barrettjackson` | **Barrett-Jackson** | `barrett-jackson.com` | Protegida Cloudflare (Proxy / Browser Remoto) |
| `rmsothebys` | **RM Sotheby's** | `rmsothebys.com` | Requer Browser Remoto JS (`SCRAPER_RENDER_API_KEY`) |
| `copart` | **Copart** | `copart.com` | SPA + Conta B2B / Browser Remoto JS |
| `iaai` | **IAAI** | `iaai.com` | Coleta HTML / Conta B2B |

---

## Principais Funcionalidades

- **Busca Nationwide (50 Estados):** consulta costa a costa nos EUA sem restringir resultados ao porto escolhido para simulação de frete, mantendo lotes de leilão sem milhagem/distância informada.
- **Filtros Encadeados (`Ano → Marca → Modelo → Geração → Versão`):** ao escolher o ano (somente veículos com `>= 30` anos para importação ao Brasil), carrega apenas as marcas daquele ano e os modelos/gerações compatíveis, evitando erros de digitação.
- **Séries Multi-Nomenclatura:** expansão automática para gerações como **Mercedes-Benz SL-Class R129** (`SL500`, `500SL`, `300SL`, `SL320`, `SL600`, `R129`).
- **Listagem Rápida & Exportação Direta:** visualização em **Cards** ou **Lista**, acesso direto ao link original de cada anúncio e geração instantânea de **PDF (com links clicáveis)** e **CSV** sem exigir envio automático de e-mail.
- **Segurança & Autenticação:** tokens Bearer por usuário, proteção BOLA/IDOR e mascaramento de credenciais.

---

## Variáveis de Ambiente Opcionais (`.env.example`)

Para ativar **Cars & Bids**, desbloquear portais com **Cloudflare** e consultar a **API oficial do eBay**, configure as variáveis listadas em [`.env.example`](file:///C:/Users/deias/.gemini/antigravity/scratch/classic-car-hunter/.env.example) no painel **Environment** do Render:

- `SCRAPER_RENDER_PROVIDER` (`scrapingbee`, `zenrows` ou `browserless`) e `SCRAPER_RENDER_API_KEY`
- `SCRAPER_PROXY_URL` (proxy residencial opcional)
- `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`

---

## Como Iniciar Localmente

```powershell
C:\Users\deias\.gemini\antigravity\scratch\classic-car-hunter\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```
Acesse `http://127.0.0.1:8080` no navegador.
