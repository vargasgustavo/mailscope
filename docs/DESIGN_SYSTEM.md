# Design System — MailScope

## 1. Direção visual

Interface desktop profissional, discreta e objetiva, inspirada na clareza organizacional de Outlook, Thunderbird, Explorador de Arquivos do Windows, Fluent Design e painéis do Visual Studio Code — sem gradientes decorativos, glassmorphism, excesso de cards ou animações supérfluas.

## 2. Design Tokens (`src/mailscope/presentation/themes/theme.py`)

| Token | Tema claro (`LIGHT`) | Tema escuro (`DARK`) | Uso |
|---|---|---|---|
| `bg` | `#F5F7FA` | `#14161A` | Fundo principal da janela e canvas atrás do cartão de leitura |
| `surface` | `#FFFFFF` | `#1D2025` | Superfícies de leitura, lista de cartões, ribbon e diálogos |
| `sidebar` | `#F0F2F5` | `#191B20` | Barra lateral de origens/pastas e navegação de Configurações |
| `rail` | `#E9EDF2` | `#131519` | Rail vertical de navegação à esquerda (estilo Novo Outlook) |
| `header_bg` | `#0F6CBD` | `#182230` | Barra superior com marca e pesquisa global centralizada |
| `border` | `#DDE1E7` | `#30343B` | Divisores de 1 px, contornos de entradas e cartões |
| `text` | `#20242B` | `#E8EBF0` | Texto principal |
| `text2` | `#626A76` | `#A1A8B3` | Metadados, legendas, cabeçalhos e barra de status |
| `primary` | `#0F6CBD` | `#60A5FA` | Ação primária, aba ativa, seleção Fluent e indicador de foco |
| `primary_soft` | `#EBF3FC` | `#1E2D42` | Realce suave de cartão selecionado e chips em hover |
| `success` | `#15803D` | `#4ADE80` | Confirmações discretas |
| `error` | `#B91C1C` | `#F87171` | Erros de validação (ex.: sintaxe de pesquisa) |
| `warning` | `#B45309` | `#FBBF24` | Borda de alerta em banners de privacidade/aviso e favoritos |

O modo `auto` consulta `QGuiApplication.styleHints().colorScheme()` para acompanhar o tema do Windows 11.

## 3. Tipografia, ícones vetoriais e densidade

- **Fonte principal:** `"Segoe UI", sans-serif` (tamanho base configurável de 8 pt a 16 pt; padrão 10 pt).
- **Fonte monoespaçada:** `Consolas, monospace` para cabeçalhos brutos, código-fonte e pré-visualização de texto.
- **Ícones vetoriais (`src/mailscope/presentation/themes/icons.py`):** desenhados via `QPainter` em 2x DPI com adaptação automática aos temas claro e escuro, além de avatares circulares determinísticos por iniciais do remetente.
- **Densidades configuráveis:** `compact` (cartões 64 px), `normal` (76 px) e `comfortable` (84 px).

## 4. Componentes padronizados

- **`MainWindow`**: barra superior estilo Outlook com busca centralizada, ribbon de comandos, rail vertical de navegação, `QSplitter` com 3 painéis redimensionáveis/ocultáveis, dock opcional da Central de processamento e barra de status com `Offline · Somente leitura`.
- **`MessageCardDelegate`**: delegado virtualizado de 3 linhas para a lista de mensagens (avatar de iniciais, remetente, assunto, prévia, selo de formato, estrela, anexos e data).
- **`DropFrame`**: zona de arrastar e soltar na tela inicial com borda tracejada ativa.
- **`SafeBrowser` (`QTextBrowser`)**: renderizador restrito dentro do cartão de leitura elevado, com zoom (`Ctrl++`, `Ctrl+-`, `Ctrl+0`).
- **`TableDialog`**: tabela reutilizável para anexos, duplicatas, comparações e estatísticas com exportação CSV/JSON.
- **`AttachmentPreviewDialog`**: visualização somente leitura de imagens e texto simples.
