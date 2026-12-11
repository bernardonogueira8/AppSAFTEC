# Changelog

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

---

## [Unreleased]

### Adicionado
- Continuação do módulo **SEI DMA** (`/sei_dma`) com captura automática do número do processo SEI na árvore (`iframe[name="ifrArvore"]`), login no **Redmine** (`redmine.saude.ba.gov.br/login`) e criação automática da tarefa em `afsesab-time-ageis/issues/new` com título, descrição, número SEI, prioridade e opção *Migração CAJ*.
- Disparo real de e-mails no módulo **Email CEAF** (`/emailceaf`) via Playwright (Outlook Web `outlook.cloud.microsoft/mail/`) com sessão persistente para suporte a MFA.
- Campos de **Título (Assunto)** e **Corpo do E-mail** com suporte à variável `{unidade}` na `EmailceafView`.
- Motor de correspondência de planilhas por prefixo normalizado (tanto para Planilhas da Unidade quanto para Planilhas do BI, incluindo suporte na Regular para envio somente com planilha BI usando o nome da coluna BI em `{unidade}`), filtro pela coluna `Status do envio` (`Enviar` / `Não enviar`), botão **Verificar arquivos (Prévia)** e geração automática de relatório Excel formatado (`relatorio_envio_email_ceaf_*.xlsx`).
- Testes unitários do módulo Email CEAF em `tests/test_emailceaf.py`.

---

## [1.2.0] - 2026-12-09

### Adicionado
- Documentação operacional para agentes e desenvolvedores em `AGENTS.md`.
- Histórico estruturado de versões em `CHANGELOG.md` reconstruído a partir das tags `v1.0.0`–`v1.1.10`.
- Helpers centralizados em `core/paths.py`, `core/security.py` (proteção de credenciais via Windows DPAPI) e `core/notifications.py`.
- Model unificado de credenciais (`models/credential_model.py`) e componente reutilizável de autenticação (`views/components/auth_step.py`).
- Script unificado e seguro de build/release em `scripts/release.ps1` com detecção automática de caminho com acentos (staging temporário ASCII para Flutter/MSBuild).
- Suíte inicial de testes automatizados com `pytest` em `tests/` e configuração do linter `ruff` no `pyproject.toml`.

### Alterado
- Migração da inicialização em `main.py` de `ft.app(main)` para `ft.run(main)` (Flet 1.x) e separação de extras `flet[desktop]` (runtime) e `flet[cli]` (dev).
- Lazy loading de bibliotecas pesadas (`pandas`, `numpy`, `httpx`, `playwright`) em `core/__init__.py` para acelerar a abertura da aplicação.
- Armazenamento de `fleting.db` e logs com rotação (`RotatingFileHandler`) em `%LOCALAPPDATA%\SAFTEC\` quando executado como aplicativo instalado.
- Dependências de desenvolvimento (`black`, `flet[cli]`, `pytest`, `ruff`) movidas para `[dependency-groups].dev` no `pyproject.toml`.
- Atualização do `README.md`, sincronização de `configs/app_config.py`, `configs/languages/pt.json`, `configs/languages/en.json` e limpeza de arquivos de IDE (`.idea/`, `.vscode/`) do índice Git.

### Corrigido
- Adicionado `EmailceafView` em `runtime_imports.py` (com `__all__` explícito) para evitar `ImportError` no executável compilado.
- Corrigidos bugs na `EmailceafView` (`_btn_open` duplicado, sincronização do tipo de programação com o controller e revalidação do botão iniciar).
- Corrigida falta de `self.page.update()` em `Sei_dmaView.voltar_passo()`.
- Corrigidas fórmulas `=SUBTOTAL(9,...)` no `PlanCeafController` para sintaxe OOXML válida (vírgula em vez de ponto e vírgula), sanitização de nomes de arquivos, proteção contra planilhas sem `UNIDADE` e eliminação de criação dupla de threads.
- Corrigido parsing de datas (`dayfirst=True`), ordem de normalização de municípios, contagem de linhas e fechamento de popup no `SigafContrapartidaController`, além da remoção do valor de teste hardcoded `485/2025` na `Sigaf_contrapartidaView`.
- Corrigida sobrescrita da variável `df` no loop de `SeiCajController`, validação da coluna `SEI` e vazamento de `FilePicker` em `page.services`.
- Corrigido retorno `None` em `ExitView.render()`, schema inconsistente em `seeds/initial.py` e API legada `ft.icons` em `core/app.py`.
- Removido `git push origin main --force` e consolidados os scripts `.bat` para delegarem ao `scripts/release.ps1`.

---

## [1.1.10] - 2026-11-11

### Adicionado
- Dependência `xlrd` para suporte à leitura de planilhas `.xls` legadas.
- Nova tela e estrutura MVC do módulo de Programação de E-mails CEAF (`/emailceaf`).

### Alterado
- Unificação do armazenamento de credenciais na tabela `users` com discriminação por `system_name`, removendo a migration separada `002_create_relember_user.py`.
- Ajustes visuais e de tradução em `HomeView`, `Plan_ceafView` e `configs/languages/pt.json`.

---

## [1.1.9] - 2026-09-09

### Alterado
- Reorganização dos scripts de empacotamento e publicação (`03_Compiler.bat` e `04_publish.bat`).
- Ajustes no `PlanCeafController` e atualização do `uv.lock`.

---

## [1.1.8] - 2026-07-08

### Adicionado
- Seleção dinâmica de modelos de documento HTML no módulo SEI CAJ a partir de `assets/templates.json`.
- Inclusão da pasta `assets/` no instalador Inno Setup (`InnoSetup/installer.iss`).
- Scripts numerados de automação de build (`01_create-setup.bat`, `02_bluid.bat`).

### Corrigido
- Adaptação da automação SEI DMA para o **SEI 5.0**, incluindo nova hierarquia de iframes (`ifrConteudoVisualizacao`) e inserção de conteúdo no editor CKEditor 5 (`inserir_conteudo_ck5`).

---

## [1.1.7] - 2026-05-27

### Corrigido
- Resolução do caminho `PLAYWRIGHT_BROWSERS_PATH` entre ambiente de desenvolvimento e executável instalado.
- Sincronização de dependências com `uv sync` no fluxo de build.

---

## [1.1.6] - 2026-05-26

### Adicionado
- Novo módulo COAFE — **Planilhas de Avaliação CEAF** (`/plan_ceaf`) para separação automática de planilhas por unidade com formatação OpenPyXL.

### Alterado
- Reorganização geral de arquivos do projeto.

---

## [1.1.3] - 2026-05-06

### Adicionado
- Instalação automatizada do navegador Firefox do Playwright (`ms-playwright/`) integrada ao processo de empacotamento com Inno Setup.

### Corrigido
- Melhorias no sistema de logging (`core/logger.py`) e diagnóstico do Playwright empacotado.
- Correções no módulo SIGAF Contrapartida e fluxo de instalação limpa.

---

## [1.1.2] - 2026-05-04

### Corrigido
- Consolidação das pastas criadas em `AppData`/`LocalAppData` pela aplicação instalada.

---

## [1.1.1] - 2026-04-29

### Adicionado
- Rota e botão de saída (`/exit`) com encerramento limpo da janela.
- Leitura dinâmica da versão da aplicação a partir de `version.py`.

### Corrigido
- Tratamento de exceções (`try/except`) no fluxo CAMAF/SIGAF.

---

## [1.1.0] - 2026-04-24

### Adicionado
- Sistema completo de auto-atualização (`/update` e verificação em background no startup via `version.json` no GitHub Releases).
- Novo `README.md` com instruções de instalação e uso com `uv` e `fleting`.

### Alterado
- Removido ambiente de homologação do fluxo operacional.

### Corrigido
- Normalização de grafia de 7 municípios no fluxo SIGAF Contrapartida (CAMAF).

---

## [1.0.1] - 2026-04-22

### Corrigido
- Correção de erro crítico na automação CAMAF/SIGAF.

---

## [1.0.0] - 2026-04-17

### Adicionado
- Lançamento inicial do **AppSAFTEC** com arquitetura MVC baseada em Flet + Fleting.
- Layout desktop com `MainLayout` (AppBar + Sidebar) adaptado aos temas Light e Dark.
- Automações iniciais: **SEI DMA**, **SEI CAJ** e **SIGAF Contrapartida** com seleção de planilhas via `FilePicker`.
- Empacotamento inicial para Windows.

---

[Unreleased]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.10...v1.2.0
[1.1.10]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.9...v1.1.10
[1.1.9]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.8...v1.1.9
[1.1.8]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.7...v1.1.8
[1.1.7]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.6...v1.1.7
[1.1.6]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.3...v1.1.6
[1.1.3]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.2...v1.1.3
[1.1.2]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.0.1...v1.1.0
[1.0.1]: https://github.com/bernardonogueira8/AppSAFTEC/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/bernardonogueira8/AppSAFTEC/releases/tag/v1.0.0
