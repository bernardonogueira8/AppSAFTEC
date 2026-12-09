# 💊 AppSAFTEC — Automações da SAFTEC

Aplicação desktop Windows desenvolvida para a **SAFTEC/DASF (SESAB-BA)** para automação de fluxos operacionais em sistemas públicos e processamento de planilhas, construída em arquitetura **MVC** com **Flet**, **Fleting** e **Playwright**.

![Arquitetura MVC](assets/Projeto_MVC.gif)

---

## 🚀 Tecnologias

- **Linguagem:** Python 3.14+
- **Interface Desktop:** [Flet](https://flet.dev/) + micro-framework MVC [Fleting](https://github.com/fleting-py/fleting)
- **Automação Web:** [Playwright](https://playwright.dev/python/) (Firefox empacotado em `ms-playwright/`)
- **Planilhas e Dados:** Pandas, OpenPyXL e xlrd
- **Gerenciador de Pacotes:** [uv](https://github.com/astral-sh/uv)
- **Distribuição e Auto-Update:** Inno Setup 6 + GitHub Releases (`version.json`)
- **Segurança Local:** Credenciais protegidas com Windows DPAPI no SQLite local

---

## 📦 Módulos

| Módulo | Rota | Descrição | Status |
|---|---|---|---|
| **SEI para DMA** | `/sei_dma` | Abertura de processo de CI, marcador `TI/DMA`, despacho (SEI 5.0 / CKEditor 5) e bloco de assinatura | Estável |
| **SEI para CAJ** | `/sei_caj` | Inclusão e assinatura de *Informação para Processo* em lote via templates HTML (`assets/templates.json`) | Ativo |
| **SIGAF Contrapartida** | `/sigaf_contrapartida` | Lançamento automatizado de repasses financeiros a partir de planilhas Excel | Ativo |
| **Planilhas CEAF** | `/plan_ceaf` | Separação de planilhas de avaliação por `UNIDADE` com formatação e fórmulas OpenPyXL | Ativo |
| **E-mails CEAF** | `/emailceaf` | Programação regular e complementar de envio de e-mails CEAF | Em desenvolvimento |
| **SIMPAS** | `/simpas_*` | Módulos de entradas/saídas e cruzamento de estoque | Planejado |
| **Auto-Update** | `/update` | Verificação em background e atualização silenciosa via GitHub Releases | Estável |

---

## 🔧 Instalação e Execução Local

Pré-requisitos: **Python 3.14+** e **`uv`** (`pip install uv`).

```powershell
# 1. Clonar o repositório
git clone https://github.com/bernardonogueira8/AppSAFTEC.git
cd AppSAFTEC

# 2. Sincronizar dependências (incluindo ferramentas dev)
uv sync

# 3. Instalar o Firefox local do Playwright
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\ms-playwright"
uv run python -m playwright install firefox

# 4. Inicializar e aplicar migrations do banco SQLite
uv run python -c "import sys; sys.argv=['fleting', 'db', 'init']; from fleting.cli.cli import main; main()"
uv run python -c "import sys; sys.argv=['fleting', 'db', 'migrate']; from fleting.cli.cli import main; main()"

# 5. Executar a aplicação
uv run python main.py
```

---

## 🧪 Qualidade e Testes

```powershell
# Executar suíte de testes unitários
uv run python -m pytest -v

# Verificar lint e organização de imports
uv run python -m ruff check core models controllers views configs tests main.py runtime_imports.py version.py

# Formatar código
uv run python -m black .
```

---

## 📦 Build e Release (Windows)

O fluxo completo de empacotamento (`flet build windows` + `Inno Setup 6` + `version.json` + publicação no GitHub) é centralizado em [`scripts/release.ps1`](scripts/release.ps1) e acessível pelos atalhos `.bat`:

- `01_create-setup.bat` — build completo (Playwright + Flet Windows + Inno Setup + opção de publicar)
- `02_bluid.bat` / `03_Compiler.bat` — recompila apenas o instalador Inno Setup
- `04_publish.bat` — publica a release já compilada no GitHub

---

## 📚 Documentação Adicional

- [AGENTS.md](AGENTS.md) — guia operacional completo da arquitetura, checklist de módulos e regras técnicas.
- [CHANGELOG.md](CHANGELOG.md) — histórico detalhado de todas as versões (`v1.0.0` até a versão atual).

---

**Desenvolvido por:** Bernardo Nogueira — SAFTEC/DASF (SESAB-BA)
