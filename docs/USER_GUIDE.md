# Manual do Usuário — MailScope

## 1. Primeiros passos

O MailScope abre e pesquisa arquivos de e-mail localmente, **sem internet**, **sem Outlook** e **sem nunca modificar os arquivos originais**.

- **Abrir arquivos:** clique em **Abrir** (`Ctrl+O`), use `Arquivo → Abrir pasta` (`Ctrl+Shift+O`) ou arraste arquivos/pastas diretamente para a janela.
- **Formatos suportados:** `.eml`, `.mht`, `.msg`, `.pst`, `.ost` (experimental), `.olm`, `.mbox` e `winmail.dat` (TNEF). Mesmo que a extensão esteja incorreta, o MailScope analisa o conteúdo e informa o formato real.
- **Modo temporário (máxima privacidade):** inicie com `--temp` ou desmarque *Manter índice persistente entre sessões* em `Configurações → Privacidade`. Todo o índice será descartado ao fechar.

## 2. Interface principal

1. **Barra superior:** abrir, exportar, extrair anexos, pesquisa global, filtros avançados, central de processamento, configurações e ajuda.
2. **Painel esquerdo (Origens e pastas):** `Todas as mensagens`, `Favoritos`, `ARQUIVOS` (com hierarquia de pastas), `TAGS`, `COLEÇÕES` e `PESQUISAS SALVAS`. Clique com o botão direito em uma origem para reindexar, exportar, abrir a Central de anexos, ver estatísticas ou fechar.
3. **Painel central (Lista de mensagens):** clique em qualquer coluna para ordenar. Use `Ctrl` ou `Shift` para seleção múltipla e botão direito para favoritar, adicionar a coleções virtuais, mostrar conversa, exportar ou extrair anexos.
4. **Painel direito (Visualização):** alterna entre **Mensagem** (HTML seguro com recursos externos bloqueados), **Texto**, **Cabeçalhos**, **Estrutura** (MIME), **Inspetor** (cadeia `Received`, `Authentication-Results`, hashes SHA-256 e avisos), **Metadados**, **Código-fonte** e **Organização** (tags, anotações e status de analisada).

## 3. Pesquisa avançada

Digite palavras livres (a busca ignora acentos) ou combine operadores:

```text
from:financeiro@empresa.com
to:ana@empresa.com
subject:"relatório mensal"
body:contrato
has:attachment
attachment:pdf
after:2026-01-01 before:2026-12-31
format:pst
folder:Entrada
tag:auditoria
collection:"Revisão 2026"
is:favorite
is:analyzed
size>1MB
-from:noreply
```

Use `Ctrl+Shift+F` para montar filtros pelo formulário visual e `Ferramentas → Salvar pesquisa atual…` para reutilizar consultas frequentes.

## 4. Anexos, exportação e ferramentas

- **Anexos:** clique duas vezes em imagens (PNG/JPG/GIF/BMP/WEBP) ou arquivos de texto simples para pré-visualizar em modo somente leitura; clique duas vezes em mensagens incorporadas (`.eml`, `.msg`, `winmail.dat`) para abri-las em janela dedicada. Arquivos potencialmente perigosos exibem `⚠` e nunca são executados. Use `Ferramentas → Central de anexos` para pesquisar todos os anexos de uma origem.
- **Exportação e conversão (`Ctrl+E`):** escolha EML, PDF, HTML seguro, TXT, MBOX, CSV ou JSON. Antes de confirmar, o diálogo exibe a matriz de compatibilidade indicando o que é preservado. Um arquivo `relatorio-exportacao.json` é sempre salvo no destino.
- **Duplicatas, Comparação e Estatísticas:** disponíveis no menu `Ferramentas`. Todos os resultados podem ser exportados em CSV ou JSON.

## 5. Solução de problemas

- **“Formato não reconhecido”:** o conteúdo do arquivo não corresponde a nenhum formato suportado ou está gravemente corrompido.
- **Arquivo PST protegido por senha:** o MailScope não quebra senhas; desproteja o arquivo em cliente autorizado se precisar consultá-lo.
- **Imagens faltando no corpo:** imagens hospedadas na internet são bloqueadas por padrão para evitar rastreamento.
- **Origem marcada como `(ausente)`:** o arquivo foi movido ou excluído no disco; feche a origem (`Ctrl+W`) e reabra no novo caminho.
