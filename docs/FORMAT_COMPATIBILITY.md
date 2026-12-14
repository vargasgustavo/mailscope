# Matriz de Compatibilidade de Formatos — MailScope

## 1. Leitura (Entrada)

| Formato | Extensões | Detecção por conteúdo | Biblioteca | Status | Variantes testadas | Limitações conhecidas |
|---|---|---|---|---|---|---|
| **EML** | `.eml`, `.mht`, `.mhtml` | Cabeçalhos RFC 5322 (≥2 headers) | Stdlib `email` | **Completo** | MIME simples, multipart (`mixed`/`alternative`/`related`), Base64/QP, UTF-8/ISO-8859-1/Win-1252, `cid:`, `message/rfc822` aninhado, sem assunto/remetente, data inválida | Mensagens drasticamente truncadas recuperam apenas cabeçalhos/partes legíveis |
| **MSG** | `.msg`, `.oft` | Assinatura CFB + streams `__substg1.0_` via `olefile` | `extract-msg` 0.58.3 (GPL-3.0) | **Validado (Unicode real)** *(ANSI real pendente)* | MSG Unicode real (`utf-16-le`, 5,17 MB, 34 destinatários, 52 cabeçalhos, 4 imagens `cid:` inline, exportação EML/HTML/TXT/JSON/PDF, 128,9 ms) + corrompido | Endereços Exchange X.500 sem SMTP ficam sem e-mail inventado; itens não-e-mail (contatos/compromissos/tarefas) têm visualização genérica com aviso |
| **PST** | `.pst` | Assinatura `!BDN` | `libpff-python` 20261030 (LGPL-3.0, alpha) | **Implementado** *(validação em PST reais >1 GB / >10 GB pendente)* | Assinatura `!BDN`, abertura RO e arquivo corrompido testados | Biblioteca upstream em estágio alpha; sem quebra de senha; PSTs fortemente criptografados não são abertos |
| **OST** | `.ost` | Assinatura `!BDN` + extensão `.ost` | `libpff-python` 20261030 | **Experimental** | Compartilha leitor PST | Suporte dependente da versão do Outlook geradora do OST |
| **OLM** | `.olm` | Assinatura ZIP + prefixo `com.microsoft.__` | `zipfile` + `defusedxml` 0.7.1 | **Implementado** *(variantes multi-versão Outlook Mac pendentes)* | Container sintético com pastas, acentuação, HTML, anexos sob demanda, ZIP bomb, path traversal e XXE | Primeira versão foca em e-mails e anexos; contatos, calendários, tarefas e notas ficam para v2.0+ |
| **Winmail.dat (TNEF)** | `.dat`, `.tnef` (qualquer nome) | Assinatura `0x223E9F78` + validação TLV | `tnefparse` 1.4.0 (LGPL-3.0) | **Completo** | Independente, incorporado em EML, sem `attOemCodepage` (fallback Win-1252 com aviso), truncado/malformado | Fluxos apenas com RTF usam fallback conservador RTF→texto |
| **MBOX** | `.mbox`, `.mbx`, `.mbs` | Linha `From ` + cabeçalhos RFC 5322 | Leitor próprio incremental | **Completo** | mboxo/mboxrd com múltiplas mensagens e linhas `>From ` escapadas | MBOX sem separador `From ` válido não é aceito |

## 2. Escrita / Conversão (Saída — RF-007 / RF-008)

| Destino | Cabeçalhos | Corpo | Anexos | Metadados MAPI | Hierarquia de pastas | Formatação | Observação |
|---|---|---|---|---|---|---|---|
| **EML** | Sim (original em EML/MBOX; reconstruído nos demais) | Sim | Sim | Não | Opcional (subpastas) | Sim | Recomendado para migração |
| **MBOX** | Sim | Sim | Sim | Não | Não (arquivo único) | Sim | Formato mboxo/mboxrd |
| **PDF** | Principais | Representação visual | Somente lista | Não | Opcional | Parcial | Explicitamente identificado como representação visual, não cópia integral |
| **HTML seguro** | Principais | Sim (sanitizado + CSP) | Somente lista | Não | Opcional | Parcial | Scripts e recursos externos removidos |
| **TXT** | Principais | Texto simples | Somente lista | Não | Opcional | Não | Alta portabilidade |
| **CSV** | Campos-chave | Não | Contagem e nomes | Não | Caminho da pasta | Não | Delimitador `;` com UTF-8 BOM |
| **JSON** | Todos disponíveis | Não | Lista com tamanho/tipo | Parcial | Caminho da pasta | Não | Estruturado para auditoria/integração |

> **Nota:** Escrita em **PST** e **MSG** não é implementada intencionalmente por ausência de biblioteca aberta validada para gravação confiável desses formatos proprietários.
