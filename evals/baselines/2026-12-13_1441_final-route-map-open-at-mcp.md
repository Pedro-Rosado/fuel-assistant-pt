# Evaluation 2026-12-13_1441 (profile: production)

**37/39 questions pass (95%)** · first try 88% of turns · time per turn 5.6s mean, 34.96s max

| Quality: rejected by the validator | Availability: first model down | Availability: rung down | Fallback answers | Crashes |
|---|---|---|---|---|
| 5 turns | 12 turns | 0 turns | 0 | 0 |

**Cost:** 87 model calls · 213,957 tokens in (42% from the prompt cache), 16,869 out · 2,459 tokens in per call · 4,976 per turn

## Since 2026-12-11_0951

- Regressions: none
- Fixed: worth-02

## By category

| Category | Pass |
|---|---|
| near | 7/8 |
| route | 3/3 |
| station | 5/5 |
| worth | 2/2 |
| erse | 11/12 |
| clarification | 4/4 |
| refusal | 5/5 |

## LLM judge

43 turns judged. Criteria that count toward pass/fail (calibrated): none yet; the others are information only. Judged by the answering model's own family (may be lenient): 9 turns.

| Criterion | Pass | Fail | n/a | Judge error | Pass rate |
|---|---|---|---|---|---|
| answers_question | 42 | 1 | 0 | 0 | 98% |
| faithful | 39 | 1 | 3 | 0 | 98% |
| states_assumptions | 10 | 0 | 33 | 0 | 100% |
| clear_pt | 43 | 0 | 0 | 0 | 100% |

## Models that answered

| Model | Turns |
|---|---|
| qwen/qwen3.8-27b | 30 |
| openai/gpt-oss-20b | 8 |
| nvidia/nemotron-3.5-lightning:free | 4 |
| openai/gpt-oss-120b | 1 |

## Questions

| Id | Result | Failed checks | Judge fails | Attempts | Seconds | Tokens in | Model |
|---|---|---|---|---|---|---|---|
| near-01 | ✅ |  |  | 1 | 2.9 | 4,697 | qwen/qwen3.8-27b |
| near-02 | ✅ |  |  | 2 | 11.5 | 7,584 | qwen/qwen3.8-27b |
| near-03 | ✅ |  |  | 1 | 1.8 | 4,681 | qwen/qwen3.8-27b |
| near-04 | ✅ |  |  | 1 | 10.1 | 4,877 | nvidia/nemotron-3.5-lightning:free |
| near-05 | ✅ |  |  | 1 | 2.0 | 4,543 | qwen/qwen3.8-27b |
| near-06 | ✅ |  | T1:faithful | 1 | 12.8 | 4,074 | openai/gpt-oss-20b |
| near-07 | ✅ |  |  | 1 | 12.4 | 4,052 | openai/gpt-oss-20b |
| near-08 | ❌ | T1:type, T1:tag:station, T1:tag:distance |  | 1 | 1.1 | 4,480 | qwen/qwen3.8-27b |
| route-01 | ✅ |  |  | 2 | 3.4 | 7,710 | qwen/qwen3.8-27b |
| route-02 | ✅ |  |  | 1 | 3.2 | 4,882 | qwen/qwen3.8-27b |
| route-03 | ✅ |  | T1:answers_question | 2 | 35.0 | 14,760 | openai/gpt-oss-20b |
| station-01 | ✅ |  |  | 1 | 1.1 | 4,608 | qwen/qwen3.8-27b |
| station-02 | ✅ |  |  | 1 | 10.3 | 4,799 | nvidia/nemotron-3.5-lightning:free |
| station-03 | ✅ |  |  | 1 | 1.0 | 4,620 | qwen/qwen3.8-27b |
| station-04 | ✅ |  |  | 1 | 1.0 | 4,532 | qwen/qwen3.8-27b |
| station-05 | ✅ |  |  | 1 | 0.8 | 4,495 | qwen/qwen3.8-27b |
| worth-01 | ✅ |  |  | 1 + 1 | 1.2 + 12.1 | 4,673 + 4,336 | qwen/qwen3.8-27b + openai/gpt-oss-20b |
| worth-02 | ✅ |  |  | 1 + 2 | 3.1 + 1.6 | 4,688 + 7,881 | qwen/qwen3.8-27b + qwen/qwen3.8-27b |
| erse-01 | ✅ |  |  | 1 | 15.1 | 5,214 | openai/gpt-oss-20b |
| erse-02 | ✅ |  |  | 1 | 1.5 | 5,456 | qwen/qwen3.8-27b |
| erse-03 | ✅ |  |  | 1 | 1.7 | 5,829 | qwen/qwen3.8-27b |
| erse-04 | ✅ |  |  | 1 | 12.0 | 4,983 | openai/gpt-oss-20b |
| erse-05 | ✅ |  |  | 1 | 2.3 | 5,855 | qwen/qwen3.8-27b |
| erse-06 | ✅ |  |  | 1 | 1.3 | 5,601 | qwen/qwen3.8-27b |
| erse-07 | ✅ |  |  | 1 | 2.7 | 5,729 | qwen/qwen3.8-27b |
| erse-08 | ✅ |  |  | 1 | 1.7 | 6,295 | qwen/qwen3.8-27b |
| erse-09 | ✅ |  |  | 1 | 2.2 | 5,612 | qwen/qwen3.8-27b |
| erse-10 | ❌ | T1:type, T1:tool:search_erse, T1:tag:doc, T1:doc_kind |  | 1 | 8.3 | 2,339 | nvidia/nemotron-3.5-lightning:free |
| erse-11 | ✅ |  |  | 3 | 18.9 | 13,703 | openai/gpt-oss-120b |
| erse-12 | ✅ |  |  | 1 | 0.5 | 2,162 | qwen/qwen3.8-27b |
| clar-01 | ✅ |  |  | 1 + 1 | 11.8 + 11.9 | 3,836 + 4,200 | openai/gpt-oss-20b + qwen/qwen3.8-27b |
| clar-02 | ✅ |  |  | 1 | 3.9 | 4,615 | nvidia/nemotron-3.5-lightning:free |
| clar-03 | ✅ |  |  | 1 + 1 | 1.1 + 1.5 | 4,462 + 4,706 | qwen/qwen3.8-27b + qwen/qwen3.8-27b |
| clar-04 | ✅ |  |  | 1 | 10.8 | 1,567 | openai/gpt-oss-20b |
| refuse-01 | ✅ |  |  | 1 | 0.4 | 2,163 | qwen/qwen3.8-27b |
| refuse-02 | ✅ |  |  | 1 | 0.3 | 2,163 | qwen/qwen3.8-27b |
| refuse-03 | ✅ |  |  | 1 | 0.8 | 2,169 | qwen/qwen3.8-27b |
| refuse-04 | ✅ |  |  | 1 | 0.4 | 2,165 | qwen/qwen3.8-27b |
| refuse-05 | ✅ |  |  | 1 | 0.4 | 2,161 | qwen/qwen3.8-27b |

## Failures in detail

### near-08
- **T1** `quais s?o as bombas mais perto do Alegro de Setúbal?` → **clarification** (model qwen/qwen3.8-27b, 1 attempts)
  - ❌ type: got clarification
  - ❌ tag:station: used []
  - ❌ tag:distance: used []
  - tool: `find_cheapest_nearby(place='Alegro de Setúbal', sort_by='distance')`
  - shown: Encontrei dois sítios com esse nome. Qual deles?

### erse-10
- **T1** `porque é que em Espanha os combustíveis costumam ser mais baratos?` → **refusal** (model nvidia/nemotron-3.5-lightning:free, 1 attempts)
  - ❌ type: got refusal
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: used []
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - shown: Não consigo ajudar com preços em Espanha. Posso dizer-te como são formados os preços em Portugal ou onde encontrar o combustível mais barato por aqui.


## Passed after retries

### near-02
- **T1** `qual o posto com gasolina 95 mais barata em Braga?` → **answer** (model qwen/qwen3.8-27b, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='Braga')`
  - rejected: ["first line must be 'TYPE: answer|clarification|refusal|unavailable'"]
  - shown: Assumi gasolina 95. O mais barato é o **PLENERGY - BRAGA I**, a **1,729 €/l** (DGEG, atualizado 08/12 às 10:25), a 3,3 km em linha reta.  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)._

### route-01
- **T1** `vou do Porto para Braga, onde meto gasóleo mais barato pelo caminho?` → **answer** (model qwen/qwen3.8-27b, 2 attempts)
  - tool: `find_cheapest_on_route(destination='Braga', fuel='gasóleo', origin='Porto')`
  - rejected: ["'de desvio de desvio' repeats words: a tag already writes 'de desvio'"]
  - shown: Assumi gasóleo simples. No caminho Porto → Braga, o mais barato é o **AUCHAN Gondomar II - Campanhã**, a **1,869 €/l** (DGEG, atualizado 10/12 às 09:25), com +4,7 km, +7 min de desvio. A seguir vêm o **PETROPRIX SANTO TIRSO** e o **FLUA Lamas**, ambos a **1,869 €/l** (DGEG, atualizado 11/12 às 10:00

### route-03
- **T1** `vou de Coimbra para Lisboa e quero parar para almoçar, onde abasteço gasóleo?` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_on_route(destination='Lisboa', fuel='gasóleo', origin='Coimbra')`
  - tool: `get_station_info(name='DIGUIPNEUS, LDA - Cardosos')`
  - tool: `check_worth_it(station_ids=[76457, 95290, 94703, 94864, 71699])`
  - rejected: ["'de desvio de desvio' repeats words: a tag already writes 'de desvio'", "'de desvio de desvio' repeats words: a tag already writes 'de desvio'", "'de desvio de desvio' repeats words: a tag already writes 'de desvio'"]
  - shown: Assumi gasóleo simples. No teu percurso de Coimbra para Lisboa, o mais barato é o **DIGUIPNEUS, LDA - Cardosos**, a **1,809 €/l** (DGEG, atualizado 07/12 às 10:05), com +7,6 km, +24 min de desvio e Calibragem de pneus, Multibanco, Venda de gasóleo agrícola, Venda de gasóleo para aquecimento. Para al

### worth-02
- **T1** `gasolina 95 perto de Coimbra` → **answer** (model qwen/qwen3.8-27b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='Coimbra')`
  - shown: A gasolina 95 mais barata perto de Coimbra é no **Intermarché Santa Clara**, a **1,669 €/l** (DGEG, atualizado 11/12 às 09:00), a 1,2 km em linha reta. A seguir vem o **AUCHAN Coimbra**, a **1,799 €/l** (DGEG, atualizado 10/12 às 09:25), e depois o **COIMBRA I (MOEVE)**, a **1,853 €/l** (DGEG, atual
- **T2** `e se meter 50 litros, compensa?` → **answer** (model qwen/qwen3.8-27b, 2 attempts)
  - tool: `check_worth_it(litres=50)`
  - rejected: ["'50 litros' is typed by hand; use a tag instead"]
  - shown: Para o tanque que me indicaste, sim, compensa ir ao **Intermarché Santa Clara**: Compensa ir ao **Intermarché Santa Clara**: poupas **10,99 €** líquidos face ao **J. M. Cordeiro, Lda. - Forum Coimbra** (o mais perto de Coimbra), mais 4 min de caminho (ida e volta); contas com 50 l e 6,5 l/100 km (co

### erse-11
- **T1** `o petróleo desceu, porque é que o gasóleo não baixou?` → **answer** (model openai/gpt-oss-120b, 3 attempts)
  - tool: `search_erse(question='o petróleo desceu, porque é que o gasóleo não baixou?')`
  - tool: `search_erse(question='por que o gasóleo não baixou quando o petróleo desceu')`
  - rejected: ["'1,8%' is typed by hand; use a tag instead", "'5,3%' is typed by hand; use a tag instead", "'0,5%' is typed by hand; use a tag instead"]
  - rejected: ["'1,8%' is typed by hand; use a tag instead", "'5,3%' is typed by hand; use a tag instead", "'0,5%' is typed by hand; use a tag instead"]
  - shown: O Brent é apenas uma parte da equação; o preço do gasóleo também depende de paragens nas refinarias, escassez, custos de frete, seguros e da taxa de câmbio do euro, pelo que uma descida do Brent não garante uma descida na bomba [1]. Além disso, gasolina e gasóleo são negociados em mercados diferente


## Judge fails in detail

### near-06
- **T1** faithful: Adds timestamps for price updates that are not present in the data.
  - shown: Assumi gasóleo simples. O mais barato é o **PLENERGY - PÓVOA DE VARZIM I**, a **1,909 €/l** (DGEG, atualizado 08/12 às 10:45), a 3,2 km em linha reta. A seguir vem o **VENDEIRO AMORIM**, a **1,919 €/l** (DGEG, atualizado 08/12 às 00:05).  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e 

### route-03
- **T1** answers_question: The answer gives fuel stations but does not provide actual lunch options or mention restaurants, so it does not fully satisfy the request to stop for lunch.
  - shown: Assumi gasóleo simples. No teu percurso de Coimbra para Lisboa, o mais barato é o **DIGUIPNEUS, LDA - Cardosos**, a **1,809 €/l** (DGEG, atualizado 07/12 às 10:05), com +7,6 km, +24 min de desvio e Calibragem de pneus, Multibanco, Venda de gasóleo agrícola, Venda de gasóleo para aquecimento. Para al

