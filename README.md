# Buscador de Preços de Ar-Condicionado — Goiânia (CEP 74911-110)

Monitor automático que roda **2 vezes por dia** via **GitHub Actions** (09h e 18h, horário de Brasília), busca ofertas reais com **cálculo de frete incluso para o CEP 74911-110** (além de opções de **retirada gratuita em lojas físicas de Goiânia / Aparecida de Goiânia**), atualiza um **painel web no GitHub Pages** e envia alertas opcionais por **Telegram** e/ou **E-mail**.

## O que é monitorado

- **2× Split Hi-Wall 9.000 BTUs** — Inverter · Classificação Energética A · Wi-Fi · 220V · Só Frio
- **2× Split Hi-Wall 12.000 BTUs** — Inverter · Classificação Energética A · Wi-Fi · 220V · Só Frio
- **1× Cassete 1 Via (18.000 vs 24.000 BTUs)** — Inverter · 220V (aceita Frio e Quente/Frio; inclui a linha **Gree G-Línea 22.000 BTUs** claramente sinalizada no comparativo de 24k)
- **Marcas:** Gree, LG, Midea e Samsung
- **Ordenação padrão:** Menor preço à vista (PIX) + frete CEP 74911-110, exibindo também parcelamento sem juros e o frete real simulado para **2 unidades** nos Splits.

### Lojas monitoradas automaticamente (preço + frete API)
- **Lojas físicas em Goiânia / RMG:** Catral (Matriz Goiânia e Aparecida de Goiânia), Fujioka (Goiânia), Fast Shop (Flamboyant)
- **Especialistas online e oficiais:** A.Dias, Poloar, Clima Rio, FrioPeças, Webcontinental, Samsung Oficial e Midea Oficial
- **Consulta rápida no painel:** links diretos para Frigelar Goiânia, Dufrio Goiânia, Novo Mundo, Leroy Merlin Goiânia, CentralAr e Loja Oficial Gree.

## Como ativar no seu GitHub (grátis)

1. **Publicar o repositório** no GitHub (público para GitHub Pages gratuito).
2. **Ativar o GitHub Pages:**
   - Acesse **Settings → Pages**
   - Em *Build and deployment → Source*, escolha **Deploy from a branch**
   - Selecione branch `main` e pasta `/docs` → clique em **Save**
   - Em ~1 minuto seu painel estará no ar em `https://<seu-usuario>.github.io/<nome-do-repo>/`.
3. **Permissão do GitHub Actions:**
   - Acesse **Settings → Actions → General → Workflow permissions**
   - Marque **Read and write permissions** → **Save** (permite que o workflow atualize `docs/data/latest.json` e `history.json` 2× por dia).
4. **Rodar manualmente pela primeira vez:**
   - Vá na aba **Actions → Monitor de Preços Ar-Condicionado (2x/dia) → Run workflow**.

## Como ativar alertas no Telegram ou E-mail (opcional)

Acesse **Settings → Secrets and variables → Actions → New repository secret**:

### Opção 1: Telegram (mais prático)
1. Fale com `@BotFather` no Telegram → `/newbot` → copie o token.
2. Envie uma mensagem para o seu bot e descubra seu `chat_id` (ex.: via `@userinfobot`).
3. Cadastre os secrets:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`

### Opção 2: E-mail (SMTP, ex.: Gmail com Senha de App)
Cadastre os secrets:
- `SMTP_HOST` (ex.: `smtp.gmail.com`)
- `SMTP_PORT` (`587`)
- `SMTP_USER` (seu e-mail)
- `SMTP_PASS` (sua Senha de App)
- `EMAIL_TO` (e-mail de destino)

## Executar localmente

```bash
pip install -r requirements.txt
python3 -m scraper.run
python3 -m unittest discover -s tests
```
