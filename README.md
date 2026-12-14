<div align="center">

# MailScope

**Visualizador universal de arquivos de e-mail para Windows 10 e Windows 11 — 100% offline, sem Outlook e estritamente somente leitura.**

[![CI](https://github.com/vargasgustavo/mailscope/actions/workflows/ci.yml/badge.svg)](https://github.com/vargasgustavo/mailscope/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/vargasgustavo/mailscope?include_prereleases&label=release&color=0F6CBD)](https://github.com/vargasgustavo/mailscope/releases)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Qt 6](https://img.shields.io/badge/UI-PySide6%20%2F%20Qt%206-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Windows 10/11](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-0078D6?logo=windows11&logoColor=white)](https://github.com/vargasgustavo/mailscope/releases)
[![License: GPL v3](https://img.shields.io/badge/License-GPL--3.0--or--later-blue.svg)](LICENSE)

Abre, pesquisa, organiza, inspeciona, extrai anexos e converte arquivos **EML · MSG · PST/OST · OLM · Winmail.dat (TNEF) · MBOX** sem depender de clientes de e-mail, cadastro ou acesso à internet.

[Baixar Release](https://github.com/vargasgustavo/mailscope/releases) · [Instalação](#-instalação-e-execução) · [Pesquisa Avançada](#-pesquisa-avançada) · [Segurança](#-segurança-e-privacidade) · [Documentação](#-documentação)

</div>

---

## Prévia da Interface

Interface desktop inspirada no **Novo Outlook para Windows 11 (Fluent Design)**, com temas claro, escuro e automático, barra de pesquisa centralizada, rail de navegação, lista virtualizada em cartões de 3 linhas com avatares de iniciais e painel de leitura em cartão elevado.

### Tema Claro — Visualização Principal
![MailScope — Tela Principal (Tema Claro)](docs/assets/02_principal_claro.png)

### Tema Escuro — Inspetor Técnico de Cabeçalhos
![MailScope — Inspetor Técnico (Tema Escuro)](docs/assets/03_principal_escuro_inspetor.png)

<details>
<summary><b>Ver mais telas (Tela Inicial, Exportação e Configurações)</b></summary>

<br>

**Tela Inicial (Arrastar e soltar + Recentes)**
![Tela Inicial](docs/assets/01_tela_inicial_claro.png)

**Diálogo de Exportação com Matriz de Compatibilidade**
![Exportação](docs/assets/05_dialogo_exportacao.png)

**Configurações Categorizadas**
![Configurações](docs/assets/06_configuracoes.png)

</details>

---

## Principais Recursos

- **Leitura universal independente do Outlook:** detecção automática pelo conteúdo binário/estrutural (não apenas pela extensão), alertando quando a extensão não corresponde ao arquivo real.
- **Imutabilidade garantida:** todos os arquivos são abertos em modo estritamente somente leitura — seus backups originais jamais são alterados.
- **Pesquisa instantânea (SQLite + FTS5):** busca global com remoção de diacríticos e operadores combináveis em menos de **150 ms** sobre **100.000 mensagens**.
- **Organização local não destrutiva:** favoritos, tags, anotações, coleções virtuais, pesquisas salvas e marcação de mensagens analisadas.
- **Gerenciamento seguro de anexos:** Central de anexos, pré-visualização somente leitura de imagens e texto simples, extração individual ou em lote sem sobrescrita e sem autoexecução.
- **Conversão e exportação profissional:** exporte para **EML, PDF, HTML seguro, TXT, MBOX, CSV e JSON** com matriz de compatibilidade prévia e relatório `relatorio-exportacao.json`.
- **Ferramentas para TI e auditoria:** Inspetor técnico (cadeia `Received`, `Authentication-Results`, SPF/DKIM/DMARC registrados vs. verificados, hashes SHA-256, árvore MIME, propriedades MAPI e código-fonte), detecção de duplicatas exatas/possíveis, comparação entre origens e estatísticas exportáveis.

---

## Formatos Suportados

| Formato | Extensões | Leitura | Exportação / Conversão | Observações |
|---|---|:---:|:---:|---|
| **EML / MHT** | `.eml`, `.mht`, `.mhtml` | Completo | EML, PDF, HTML, TXT, MBOX, CSV, JSON | RFC 5322, MIME, charsets, imagens `cid:`, `message/rfc822` aninhadas |
| **MSG** | `.msg`, `.oft` | Implementado | EML, PDF, HTML, TXT, MBOX, CSV, JSON | Propriedades MAPI, anexos, MSG aninhados; sem inventar SMTP para X.500 |
| **PST / OST** | `.pst`, `.ost` | Implementado* | Conjunto de EML, PDF, HTML, TXT, MBOX, CSV, JSON | Pastas e leitura incremental sob demanda via `libpff-python` (*OST experimental; sem quebra de senha) |
| **OLM** | `.olm` | Implementado | Conjunto de EML, PDF, HTML, TXT, MBOX, CSV, JSON | ZIP/ZIP64 + XML seguro (`defusedxml`), proteção contra ZIP bombs e XXE |
| **Winmail.dat** | `.dat`, `.tnef` | Completo | EML, PDF, HTML, TXT, MBOX, CSV, JSON | Independente ou incorporado em EML/MSG |
| **MBOX** | `.mbox`, `.mbx`, `.mbs` | Completo | EML, PDF, HTML, TXT, MBOX, CSV, JSON | Streaming mboxo/mboxrd por deslocamento de bytes |

> Consulte a matriz completa e limitações conhecidas em [docs/FORMAT_COMPATIBILITY.md](docs/FORMAT_COMPATIBILITY.md).

---

## Instalação e Execução

### Opção 1 — Baixar versão pronta (Windows 10 / 11 x64)

Acesse a página de [**Releases**](https://github.com/vargasgustavo/mailscope/releases):
- **Instalador Windows (`MailScope-Setup-*.exe`):** instalação por usuário (Windows 10 e 11) com registro em **Abrir com** e **Aplicativos padrão**, suporte a instância única para anexos abertos a partir de outros softwares e desinstalação limpa.
- **Versão portátil (`MailScope-portable-win64.zip`):** extraia e execute `MailScope.exe` — não exige Python nem instalação (você pode registrar em **Abrir com** / **Aplicativos padrão** pelo menu `Configurações → Associações`).
- Verifique a integridade dos binários com `SHA256SUMS.txt`.

### Opção 2 — Executar a partir do código-fonte

Requisitos: **Python 3.12+** (validado em Python 3.13 no Windows 11).

```powershell
git clone https://github.com/vargasgustavo/mailscope.git
cd mailscope
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\scripts\run.ps1
```

Para abrir em **modo de sessão temporária** (nenhum índice é mantido após fechar):

```powershell
.\.venv\Scripts\python -m mailscope --temp
```

### Empacotar localmente (executável + portátil + instalador)

```powershell
.\.venv\Scripts\python -m pip install pyinstaller
.\scripts\build.ps1
```

---

## Pesquisa Avançada

Combine palavras livres (insensíveis a acentos) com operadores na barra de busca (`Ctrl+F`) ou pelo formulário visual (`Ctrl+Shift+F`):

```text
from:financeiro@empresa.com     to:ana@empresa.com
subject:"relatório mensal"      body:contrato
has:attachment                  attachment:pdf
after:2026-01-01                before:2026-12-31
format:pst                      folder:Entrada
tag:auditoria                   collection:"Revisão Q4"
is:favorite                     is:analyzed
msgid:abc123@example.com        size>1MB
-from:noreply                   (negação com prefixo -)
```

### Atalhos Principais

| Atalho | Ação | Atalho | Ação |
|---|---|---|---|
| `Ctrl+O` / `Ctrl+Shift+O` | Abrir arquivo(s) / pasta | `Ctrl+F` / `Ctrl+Shift+F` | Pesquisar / Pesquisa avançada |
| `Ctrl+E` / `Ctrl+P` | Exportar / Imprimir | `Ctrl+D` | Favoritar mensagem |
| `Ctrl+W` / `Ctrl+Tab` | Fechar / Alternar origem | `Ctrl++` / `Ctrl+-` / `Ctrl+0` | Zoom do corpo da mensagem |
| `F1` / `F5` | Ajuda / Atualizar | `Esc` | Cancelar tarefa em andamento |

---

## Segurança e Privacidade

Todo arquivo importado é tratado como potencialmente hostil:

- **100% offline:** zero telemetria, zero nuvem, zero requisições de rede.
- **Renderizador restrito (`SafeBrowser`):** HTML sanitizado por whitelist (remoção de `<script>`, `<iframe>`, `<form>`, eventos `on*`, CSS `url()`, `javascript:`), bloqueio determinístico de `http:`, `https:`, `file:` e `qrc:` em `loadResource()`, e confirmação explícita exibindo a URL completa antes de abrir links externos.
- **Proteção de containers e sistema de arquivos:** `defusedxml` com `forbid_dtd=True` (bloqueio XXE), guardas contra ZIP bombs e *path traversal*, limites de profundidade de recursão, gravação exclusiva (`mode='xb'`) sem sobrescrita e sinalização `⚠` em anexos perigosos (`.exe`, `.ps1`, `.docm`, `.lnk`, etc.) sem jamais autoexecutá-los.
- **Logs redigidos e controle local:** filtro `RedactingFilter` mascara endereços de e-mail nos logs; modo `--temp` e opção de limpeza total em `Configurações → Dados locais`.

---

## Desempenho (Benchmarks Reais)

Medidos em Windows 11 x64 (`Python 3.13.14` · `PySide6 6.12.1` · `SQLite WAL + FTS5`) com `benchmarks/run_benchmarks.py`:

| Operação | Meta | Resultado medido |
|---|---|---|
| Inicialização fria até janela pronta | ≤ 3.000 ms | **491,3 ms** |
| Memória em repouso (RSS) | < 200 MB | **64,0 MB** |
| Abertura de EML pequeno (MIME + CID + TNEF + RFC822) | ≤ 1.000 ms | **1,94 ms** |
| Indexação de 100.000 mensagens sintéticas | Sem congelar UI | **7,79 s** (~12.836 msgs/s) |
| Pesquisa FTS5 em 100.000 mensagens indexadas | ≤ 500 ms | **31,6 ms – 149,7 ms** |
| Memória após indexar e consultar 100.000 registros | < 500 MB | **55,7 MB** |

---

## Arquitetura

Monólito modular em 4 camadas (`Presentation → Application → Domain ← Infrastructure`) com leitores plugáveis sob o contrato `SourceReader` / `ReaderFactory`:

```mermaid
flowchart TD
    UI["Presentation (PySide6 / Fluent UI)"] --> APP["Application (Library · Search · Workers)"]
    APP --> DOM["Domain (Models · Contracts · Exceptions)"]
    APP --> DB["SQLite + FTS5 (referências e metadados)"]
    APP --> EXP["Exporters (EML · PDF · HTML · TXT · MBOX · CSV · JSON)"]
    APP --> REG["Parser Registry (detecção por conteúdo)"]
    REG --> EML["EML"] & MSG["MSG"] & PST["PST/OST"] & OLM["OLM"] & TNEF["TNEF"] & MBOX["MBOX"]
    UI --> SEC["Sanitizer & SafeBrowser"]
    EML & MSG & PST & OLM & TNEF & MBOX --> FS["Origens locais (somente leitura)"]
```

---

## Desenvolvimento e Testes

```powershell
python -m ruff check src tests benchmarks
$env:QT_QPA_PLATFORM="offscreen"; .\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python benchmarks\run_benchmarks.py
```

---

## Documentação

| Grupo | Documentos |
|---|---|
| **Projeto** | [ROADMAP.md](ROADMAP.md) · [TASKS.md](TASKS.md) · [CHANGELOG.md](CHANGELOG.md) · [LICENSE](LICENSE) · [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |
| **Engenharia** | [SOFTWARE_REQUIREMENTS.md](docs/SOFTWARE_REQUIREMENTS.md) · [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [USE_CASES.md](docs/USE_CASES.md) · [DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) |
| **Interface** | [DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) · [UI_UX_GUIDELINES.md](docs/UI_UX_GUIDELINES.md) |
| **Segurança** | [SECURITY.md](docs/SECURITY.md) · [THREAT_MODEL.md](docs/THREAT_MODEL.md) |
| **Validação** | [TEST_PLAN.md](docs/TEST_PLAN.md) · [PERFORMANCE_BENCHMARKS.md](docs/PERFORMANCE_BENCHMARKS.md) · [FORMAT_COMPATIBILITY.md](docs/FORMAT_COMPATIBILITY.md) |
| **Operação** | [INSTALLATION.md](docs/INSTALLATION.md) · [USER_GUIDE.md](docs/USER_GUIDE.md) · [DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md) |

---

## Licença

Distribuído sob a licença **GPL-3.0-or-later** ([LICENSE](LICENSE)), em compatibilidade com `extract-msg` (GPL-3.0) e `PySide6` / `libpff-python` / `tnefparse` (LGPL-3.0). Consulte [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) para detalhes completos das bibliotecas de terceiros.
