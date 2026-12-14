# Benchmarks de Desempenho — MailScope

## 1. Ambiente de medição

- **Sistema operacional:** Windows 11 (64 bits)
- **Runtime:** Python 3.13.14 · PySide6 6.12.1 · SQLite 3 (WAL + FTS5)
- **Script reproduzível:** `benchmarks/run_benchmarks.py`
- **Comando:** `.\.venv\Scripts\python benchmarks\run_benchmarks.py`

## 2. Resultados reais medidos vs. metas iniciais

| Operação | Meta inicial (seção 24) | Resultado medido | Status |
|---|---|---|---|
| Inicialização (processo frio até janela Qt pronta) | Até 3.000 ms | **491,3 ms** *(319,6 ms internos)* | Atendida |
| Memória em repouso (Working Set / RSS) | < 200 MB | **64,0 MB** | Atendida |
| Abertura de EML pequeno (com HTML, CID, PDF, TNEF e RFC822) | Até 1.000 ms | **1,94 ms** *(mediana de 5 execuções)* | Atendida |
| Abertura de MSG Unicode real (5,17 MB, 34 destinatários, 4 imagens CID) | Até 1.000 ms | **128,9 ms** *(detecção 251,9 ms; indexação 135,0 ms)* | Atendida |
| Abertura de Winmail.dat (TNEF) pequeno | — | **0,90 ms** *(mediana de 5 execuções)* | Atendida |
| Abertura de OLM sintético (25 mensagens + anexos) | — | **4,39 ms** *(mediana de 5 execuções)* | Atendida |
| Indexação de 100.000 mensagens sintéticas (SQLite + FTS5) | Sem congelar UI | **7,79 s** (~12.836 msgs/s; DB 59,18 MB) | Atendida |
| Memória após indexar e consultar 100.000 registros | < 500 MB | **55,7 MB** | Atendida |
| Pesquisa `orcamento` em 100k registros (37.500 hits) | Até 500 ms | **139,6 ms** | Atendida |
| Pesquisa `from:u42@example.com` em 100k registros (200 hits) | Até 500 ms | **82,0 ms** | Atendida |
| Pesquisa `fatura after:2020-02-01` em 100k registros (20.692 hits) | Até 500 ms | **108,0 ms** | Atendida |
| Pesquisa `subject:viagem` em 100k registros (12.500 hits) | Até 500 ms | **31,6 ms** | Atendida |
| Pesquisa `projeto -from:u1@example.com` em 100k registros (37.300 hits) | Até 500 ms | **149,7 ms** | Atendida |

## 3. Otimizações implementadas

- **Modelo virtualizado paginado (`MessageTableModel`):** carrega blocos de 400 linhas via `canFetchMore`/`fetchMore`, sem criar widgets individuais por mensagem.
- **Carregamento sob demanda + LRU:** corpos completos e anexos só são lidos quando selecionados ou exportados; caches limitados de leitores (8) e mensagens (64, configurável).
- **Indexação em lotes (`BATCH = 500`) e WAL:** reduz `fsync` e permite leitura da UI durante indexação em worker assíncrono.
- **Debounce de 300 ms na busca:** evita consultas intermediárias durante digitação rápida.

## 4. Ressalvas

- Os benchmarks acima validam o núcleo, SQLite/FTS5, interface PySide6 e parsers EML/TNEF/OLM em massa sintética.
- Tempos de abertura de MSG pequeno real e navegação em PST reais de 1 GB / >10 GB dependem diretamente do desempenho de `extract-msg` e `libpff-python` e devem ser medidos novamente quando amostras reais autorizadas estiverem disponíveis.
