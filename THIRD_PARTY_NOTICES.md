# Avisos de Bibliotecas de Terceiros (THIRD_PARTY_NOTICES)

O MailScope é distribuído sob a licença **GPL-3.0-or-later** para manter plena compatibilidade com as dependências diretas de código aberto listadas abaixo. Nenhuma biblioteca paga ou proprietária é utilizada.

## Dependências diretas (runtime)

| Biblioteca | Versão validada | Licença | Finalidade | Observações |
|---|---|---|---|---|
| **PySide6 / Qt 6** (`PySide6-Essentials`) | 6.12.1 | LGPL-3.0 / GPL-3.0 | Interface gráfica desktop e geração de PDF | QtWebEngine excluído do pacote final |
| **extract-msg** | 0.58.3 | GPL-3.0 | Leitura de arquivos Outlook `.msg` | Determina compatibilidade GPL-3.0 na distribuição |
| **libpff-python** (`pypff`) | 20261030 | LGPL-3.0-or-later | Leitura de arquivos `.pst` e `.ost` | Projeto declara estágio alpha; tratado com proteção contra falhas |
| **tnefparse** | 1.4.0 | LGPL-3.0 | Decodificação de `winmail.dat` (TNEF) | Sem execução de anexos |
| **defusedxml** | 0.7.1 | PSF-2.0 | Leitura segura de XML em containers `.olm` | Proteção contra XXE e expansão de entidades |

## Dependências transitivas relevantes

| Biblioteca | Versão validada | Licença | Trazida por |
|---|---|---|---|
| `olefile` | 0.47 | BSD-2-Clause | `extract-msg` |
| `compressed-rtf` | 1.0.7 | MIT | `extract-msg` |
| `RTFDE` | 0.1.2.2 | LGPL-3.0 | `extract-msg` |
| `beautifulsoup4` | 4.15.0 | MIT | `extract-msg` |
| `tzdata` / `tzlocal` | 2026.6 / 5.4.5 | Apache-2.0 / MIT | `extract-msg` |
| `cryptography` | 51.0.1 | Apache-2.0 OR BSD-3-Clause | `msoffcrypto-tool` (`extract-msg`) |
| `oletools` | 0.60.2 | BSD-like / MIT | `extract-msg` |

## Dependências de desenvolvimento e empacotamento (não empacotadas no executável)

| Biblioteca | Versão validada | Licença | Finalidade |
|---|---|---|---|
| `pytest` | 9.2.0 | MIT | Testes unitários, integração e segurança |
| `pytest-qt` | 4.5.0 | MIT | Testes de interface Qt |
| `ruff` | 0.15.21 | MIT | Lint e verificação estática |
| `PyInstaller` | >= 6.0 | GPL-2.0-or-later com exceção bootloader | Empacotamento Windows |
| `Inno Setup` | 6.x | Inno Setup License | Instalador Windows opcional |

## Política de licenciamento

- Ao redistribuir binários compilados do MailScope que incorporem `extract-msg` (GPL-3.0), o código-fonte correspondente e este arquivo `THIRD_PARTY_NOTICES.md` devem acompanhar a distribuição conforme os termos da GPL-3.0.
- Caso uma distribuição futura exija licença permissiva (MIT/Apache), `extract-msg` deverá ser substituído por parser MSG próprio sobre `olefile` (BSD-2-Clause) + MS-OXMSG.
