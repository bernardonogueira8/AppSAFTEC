# AGENTS.md — Guia Operacional do AppSAFTEC

Este documento define a arquitetura, convenções, fluxos de trabalho e regras obrigatórias para agentes de IA e desenvolvedores que atuam no repositório **AppSAFTEC**.

---

## 1. Visão Geral do Projeto

O **AppSAFTEC** é uma aplicação desktop Windows desenvolvida para a **SAFTEC/DASF (SESAB-BA)** com foco em:

- Automação de fluxos web em sistemas públicos (SEI Bahia, SIGAF e SIMPAS) via **Playwright (Firefox)**.
- Processamento, separação e estilização de planilhas operacionais (CEAF/COAFE) via **Pandas**, **OpenPyXL** e **xlrd**.
- Distribuição desktop empacotada com **Flet + Inno Setup 6** e atualização automática via **GitHub Releases**.

---

## 2. Stack e Comandos Essenciais

- **Python**: `>=3.14` (definido em `.python-version` e `pyproject.toml`).
- **Gerenciador de ambiente**: `uv`.
- **UI**: `flet >= 0.84.0` + micro-framework MVC `fleting == 1.1.34`.
- **Automação Web**: `playwright >= 1.58.0` (navegador empacotado em `ms-playwright/`).
- **Banco local**: SQLite (`fleting.db`).

### Comandos do dia a dia (Windows / PowerShell)

```powershell
# Sincronizar dependências (incluindo grupo dev)
uv sync

# Inicializar e aplicar migrations do banco local
uv run fleting db init
uv run fleting db migrate

# Executar a aplicação localmente
uv run fleting run
# ou diretamente:
uv run python main.py

# Instalar Firefox do Playwright na pasta local do projeto
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\ms-playwright"
uv run playwright install firefox

# Formatar código e rodar testes
uv run black .
uv run pytest
```

---

## 3. Mapa Arquitetural (MVC)

```text
AppSAFTEC/
├── main.py                     # Ponto de entrada (janela desktop, i18n, Router, update check)
├── version.py                  # Fonte única da versão em runtime (APP_VERSION)
├── runtime_imports.py          # Imports estáticos obrigatórios para empacotamento Flet
├── pyproject.toml              # Metadados, dependências e config [tool.flet]
├── assets/                     # Imagens, ícones e templates.json (SEI CAJ)
├── configs/
│   ├── app_config.py           # Dimensões de tela e tema padrão
│   ├── database.py             # Configuração SQLite
│   ├── routes.py               # Declaração de rotas, menus e carregamento dinâmico de views
│   └── languages/              # Traduções pt.json e en.json
├── core/
│   ├── __init__.py             # Exports centrais (lazy loading de libs pesadas + APP_NAME)
│   ├── paths.py                # Resolução unificada de caminhos (dev vs executável instalado)
│   ├── security.py             # Proteção de credenciais com Windows DPAPI
│   ├── database.py             # Conexão SQLite com path seguro em AppData quando instalado
│   ├── base_model.py / orm.py  # Mini ORM SQLite do Fleting
│   ├── migrations.py           # Controle da tabela _fleting_migrations
│   ├── router.py               # Roteamento SPA das views
│   ├── logger.py               # Logging com rotação em logs/ ou %LOCALAPPDATA%\SAFTEC\logs
│   ├── i18n.py                 # Carregamento de traduções
│   ├── notifications.py        # Helper thread-safe de SnackBar/notificações
│   ├── state.py                # Estado global simples (AppState)
│   └── error_handler.py        # Tratamento global de exceções não capturadas
├── models/                     # Acesso a dados (CredentialModel compartilhado + models por módulo)
├── controllers/                # Regras de negócio, Playwright, Pandas/OpenPyXL, update
├── views/
│   ├── components/             # Componentes reutilizáveis (ex.: AuthStep)
│   ├── layouts/main_layout.py  # AppBar + Sidebar + área principal
│   └── pages/                  # Views de cada rota
├── migrations/                 # Migrations SQLite versionadas
├── seeds/                      # Dados iniciais de desenvolvimento
├── scripts/                    # Scripts de automação de build/release
├── InnoSetup/installer.iss     # Definição do instalador Windows
└── tests/                      # Testes unitários (pytest)
```

### Estado dos Módulos

| Rota | Módulo | Status |
|---|---|---|
| `/` | `HomeView` | Estável |
| `/sei_dma` | `Sei_dmaView` / `SeiDmaController` | Estável (adaptado ao SEI 5.0 / CKEditor 5) |
| `/sei_caj` | `Sei_cajView` / `SeiCajController` | Ativo (templates dinâmicos via `assets/templates.json`) |
| `/sigaf_contrapartida` | `Sigaf_contrapartidaView` / `SigafContrapartidaController` | Ativo |
| `/plan_ceaf` | `Plan_ceafView` / `PlanCeafController` | Ativo |
| `/emailceaf` | `EmailceafView` / `EmailceafController` | Em desenvolvimento (UI pronta, envio real pendente) |
| `/simpas_entradas_saidas` | `Simpas_entradas_saidasView` | Placeholder (oculto ou em desenvolvimento) |
| `/simpas_estoque` | `Simpas_estoqueView` | Placeholder (oculto) |
| `/update` | `UpdateView` / `UpdateController` | Estável (auto-update via GitHub Releases) |
| `/exit` | `ExitView` / `ExitController` | Estável |

---

## 4. Checklist Obrigatório ao Criar ou Alterar um Módulo

Sempre que adicionar uma nova tela/automação:

1. **MVC**: crie `models/<modulo>_model.py` (ou reutilize `models/credential_model.py` se apenas salvar credenciais), `controllers/<modulo>_controller.py` e `views/pages/<modulo>_view.py`.
2. **Rota**: registre em `configs/routes.py` (`path`, `view`, `label`, `icon`, `show_in_top`, `show_in_bottom`).
3. **Empacotamento (CRÍTICO)**: adicione o import explícito da View em `runtime_imports.py`. Como `configs/routes.py` usa `importlib.import_module()`, qualquer View ausente em `runtime_imports.py` **quebrará com `ImportError` no executável compilado pelo `flet build windows`**.
4. **Traduções**: adicione a chave correspondente em **ambos** `configs/languages/pt.json` e `configs/languages/en.json`.
5. **Banco de dados**: se criar novas tabelas ou colunas, adicione uma nova migration em `migrations/` (nunca altere `001_initial.py` quebrando bancos existentes).
6. **Changelog**: registre a mudança em `CHANGELOG.md` na seção `[Unreleased]`.

---

## 5. Regras Técnicas e Armadilhas Conhecidas

### 5.1 Flet 0.84+
- Use `ft.Icons.*`, `ft.Colors.*`, `ft.Button`, `ft.Padding.*`, `ft.BorderRadius.*` e `ft.run(main)`.
- `FilePicker` deve ser adicionado em `page.services` **apenas uma vez** (sempre verifique `if picker not in self.page.services:` para evitar vazamento de controles entre navegações).
- Toda view deve retornar um `ft.Control` válido em `render()` (nunca `None`).

### 5.2 Concorrência e Thread-Safety
- **Nunca** execute Playwright, downloads HTTP ou processamento pesado de planilhas na thread principal da UI.
- **Nunca** chame `self.page.update()` ou `self.page.overlay.append()` diretamente de uma thread secundária sem coordenação com a event loop. Use `core.notifications` ou `asyncio.run_coroutine_threadsafe`.
- Não crie camadas duplicadas de thread (ex.: `run_in_executor` chamando um método que abre outra `threading.Thread`).

### 5.3 Caminhos em Desenvolvimento vs Executável Compilado
- Use sempre os helpers de `core/paths.py` em vez de recalcular `sys.executable` ou `__file__` manualmente:
  - **Assets** (ex.: `templates.json`): verifica `assets/` em dev e `data/flutter_assets/assets/` com fallback para `assets/` no `.exe`.
  - **Playwright**: `PLAYWRIGHT_BROWSERS_PATH` precisa ser definido **antes** de importar `playwright` (feito automaticamente ao usar `core.paths.configure_playwright_env()`).
  - **Dados persistentes (`fleting.db`) e Logs**: em produção (executável instalado), ficam em `%LOCALAPPDATA%\SAFTEC\data` e `%LOCALAPPDATA%\SAFTEC\logs` para sobreviverem às desinstalações silenciosas do auto-update.

### 5.4 OpenPyXL / Excel
- Fórmulas gravadas via OpenPyXL **devem** usar sintaxe inglesa/OOXML com vírgula `,` (ex.: `=SUBTOTAL(9,F3:F20)`), nunca ponto e vírgula `;`. O Excel traduz automaticamente para a localidade do usuário ao abrir o arquivo.

### 5.5 Segurança e Dados Sensíveis
- **Nunca** salve senhas em texto puro no SQLite; use `core/security.py` (Windows DPAPI).
- **Nunca** commite `data/fleting.db`, arquivos `logs/`, `.xlsx`/`.xls` reais com dados de pacientes ou processos, arquivos `.exe`, nem pastas de IDE (`.idea/`, `.vscode/`).
- **Nunca** inclua valores de teste hardcoded em campos de formulário de produção (use `hint_text`).

### 5.6 Git, Versionamento e Releases
- Fluxo de branches: `feature/<nome>` → `develop` → `main`.
- **Proibido** usar `git push --force` na branch `main` em qualquer script ou comando.
- Siga **Semantic Versioning (`MAJOR.MINOR.PATCH`)** e **Keep a Changelog**.
- Ao gerar release, mantenha **4 lugares sincronizados**:
  1. `version.py` (`APP_VERSION`)
  2. `pyproject.toml` (`[project].version`)
  3. `InnoSetup/installer.iss` (`AppVersion` e `OutputBaseFilename`)
  4. `CHANGELOG.md` (mover itens de `[Unreleased]` para `[X.Y.Z] - YYYY-MM-DD`)
- **Não** delete `uv.lock` nem faça upgrade automático de dependências (`uv add ... --upgrade`) durante o script de build de release; builds devem ser reprodutíveis.

### 5.7 Padrão de Commits
Use Conventional Commits:
- `feat(escopo): descrição` — nova funcionalidade
- `fix(escopo): descrição` — correção de bug
- `refactor(escopo): descrição` — refatoração sem alterar comportamento
- `chore(escopo): descrição` — manutenção, bump de versão, build
- `docs(escopo): descrição` — documentação (`README.md`, `AGENTS.md`, `CHANGELOG.md`)
- `test(escopo): descrição` — adição ou ajuste de testes
