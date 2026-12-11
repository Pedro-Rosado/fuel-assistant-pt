# Evaluation 2026-12-11_0951 (profile: production, repeat 3)

**29/30 questions pass in all 3 runs (97%)** · first try 92% of turns · time per turn 4.6s mean, 30.34s max

| Quality: rejected by the validator | Availability: first model down | Availability: rung down | Fallback answers | Crashes |
|---|---|---|---|---|
| 7 turns | 50 turns | 2 turns | 1 | 0 |

**Cost:** 188 model calls · 341,206 tokens in (26% from the prompt cache), 40,392 out · 1,815 tokens in per call · 3,345 per turn

**Flaky** (pass in some runs only): worth-02

## Since 2026-12-10_1233

- Regressions: none
- Fixed: near-04, station-01, station-02, station-04

## By category

| Category | Pass |
|---|---|
| near | 7/7 |
| route | 3/3 |
| station | 5/5 |
| worth | 1/2 |
| erse | 4/4 |
| clarification | 4/4 |
| refusal | 5/5 |

## LLM judge

101 turns judged. Criteria that count toward pass/fail (calibrated): none yet; the others are information only. Judged by the answering model's own family (may be lenient): 32 turns.

| Criterion | Pass | Fail | n/a | Judge error | Pass rate |
|---|---|---|---|---|---|
| answers_question | 97 | 2 | 0 | 2 | 98% |
| faithful | 86 | 0 | 13 | 2 | 100% |
| states_assumptions | 22 | 0 | 77 | 2 | 100% |
| clear_pt | 99 | 0 | 0 | 2 | 100% |

## Models that answered

| Model | Turns |
|---|---|
| qwen/qwen3.8-27b | 49 |
| openai/gpt-oss-20b | 32 |
| nvidia/nemotron-3.5-lightning:free | 18 |
| openai/gpt-oss-120b | 2 |
| fallback | 1 |

## Questions

| Id | Result | Failed checks | Judge fails | Attempts | Seconds | Tokens in | Model |
|---|---|---|---|---|---|---|---|
| near-01 | ✅ 3/3 |  |  | 1 · 1 · 1 | 2.7 · 1.5 · 12.4 | 3,947 · 3,947 · 4,267 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free |
| near-02 | ✅ 3/3 |  |  | 1 · 1 · 1 | 1.7 · 1.5 · 9.6 | 3,959 · 3,959 · 4,275 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free |
| near-03 | ✅ 3/3 |  |  | 1 · 1 · 1 | 6.9 · 1.2 · 11.1 | 4,092 · 3,931 · 4,240 | nvidia/nemotron-3.5-lightning:free · qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free |
| near-04 | ✅ 3/3 |  |  | 1 · 1 · 1 | 2.3 · 2.0 · 11.2 | 3,940 · 3,940 · 4,253 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free |
| near-05 | ✅ 3/3 |  |  | 1 · 2 · 1 | 1.7 · 1.8 · 17.5 | 3,793 · 5,939 · 3,410 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free |
| near-06 | ✅ 3/3 |  |  | 1 · 1 · 1 | 2.3 · 6.5 · 11.5 | 3,966 · 4,132 · 4,279 | qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free · nvidia/nemotron-3.5-lightning:free |
| near-07 | ✅ 3/3 |  |  | 1 · 1 · 1 | 2.8 · 1.5 · 14.7 | 3,943 · 3,943 · 4,253 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free |
| route-01 | ✅ 3/3 |  |  | 1 · 1 · 1 | 14.0 · 12.8 · 12.5 | 3,501 · 3,501 · 3,501 | openai/gpt-oss-20b · openai/gpt-oss-20b · openai/gpt-oss-20b |
| route-02 | ✅ 3/3 |  |  | 1 · 1 · 1 | 3.5 · 3.5 · 2.9 | 4,138 · 4,138 · 2,992 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| route-03 | ✅ 3/3 |  | R2:T1:answers_question, R3:T1:answers_question | 1 · 1 · 1 | 3.5 · 2.3 · 2.5 | 4,108 · 4,108 · 2,961 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| station-01 | ✅ 3/3 |  |  | 1 · 2 · 1 | 12.0 · 7.7 · 1.6 | 3,291 · 6,195 · 2,757 | openai/gpt-oss-20b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| station-02 | ✅ 3/3 |  |  | 1 · 1 · 1 | 1.0 · 10.1 · 1.2 | 3,868 · 4,033 · 2,768 | qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b |
| station-03 | ✅ 3/3 |  |  | 1 · 1 · 1 | 1.3 · 0.9 · 2.4 | 3,876 · 3,876 · 4,485 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| station-04 | ✅ 3/3 |  |  | 1 · 1 · 1 | 1.2 · 1.2 · 1.7 | 3,788 · 3,800 · 2,679 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| station-05 | ✅ 3/3 |  |  | 1 · 1 · 1 | 0.8 · 1.1 · 1.2 | 3,723 · 3,723 · 2,645 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| worth-01 | ✅ 3/3 |  |  | 1 + 2 · 1 + 3 · 1 + 2 | 11.6 + 16.0 · 1.4 + 22.4 · 1.8 + 5.5 | 3,351 + 8,452 · 3,933 + 16,558 · 2,817 + 4,807 | openai/gpt-oss-20b + nvidia/nemotron-3.5-lightning:free · qwen/qwen3.8-27b + openai/gpt-oss-120b · openai/gpt-oss-20b + openai/gpt-oss-120b |
| worth-02 | ⚠️ 2/3 | R3:T2:tool:check_worth_it, R3:T2:arg:check_worth_it.litres, R3:T2:tag:worth, R3:T2:no_fallback |  | 1 + 2 · 1 + 2 · 1 + 3 | 10.4 + 23.1 · 1.0 + 30.3 · 1.6 + 2.7 | 4,247 + 5,076 · 3,938 + 8,409 · 2,815 + 1,332 | nvidia/nemotron-3.5-lightning:free + openai/gpt-oss-20b · qwen/qwen3.8-27b + nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b + fallback |
| erse-01 | ✅ 3/3 |  |  | 1 · 1 · 1 | 3.1 · 1.0 · 0.5 | 1,792 · 1,792 · 1,258 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| erse-02 | ✅ 3/3 |  |  | 1 · 1 · 1 | 0.4 · 0.6 · 0.7 | 1,789 · 1,789 · 1,255 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| erse-03 | ✅ 3/3 |  |  | 1 · 1 · 1 | 0.6 · 0.5 · 0.6 | 1,795 · 1,795 · 1,260 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| erse-04 | ✅ 3/3 |  |  | 1 · 1 · 1 | 0.4 · 0.5 · 0.8 | 1,791 · 1,791 · 1,257 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · openai/gpt-oss-20b |
| clar-01 | ✅ 3/3 |  |  | 1 + 1 · 1 + 1 · 1 + 1 | 5.0 + 4.5 · 1.0 + 1.0 · 1.2 + 1.5 | 3,851 + 4,195 · 3,705 + 4,050 · 2,616 + 2,919 | qwen/qwen3.8-27b + qwen/qwen3.8-27b · qwen/qwen3.8-27b + qwen/qwen3.8-27b · openai/gpt-oss-20b + openai/gpt-oss-20b |
| clar-02 | ✅ 3/3 |  |  | 1 · 1 · 1 | 1.0 · 9.5 · 0.8 | 3,702 · 3,996 · 2,614 | qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b |
| clar-03 | ✅ 3/3 |  |  | 1 + 1 · 1 + 1 · 1 + 1 | 2.1 + 13.6 · 1.4 + 15.7 · 1.4 + 1.2 | 3,718 + 3,531 · 3,718 + 3,527 · 2,632 + 2,837 | qwen/qwen3.8-27b + openai/gpt-oss-20b · qwen/qwen3.8-27b + openai/gpt-oss-20b · openai/gpt-oss-20b + openai/gpt-oss-20b |
| clar-04 | ✅ 3/3 |  |  | 1 · 1 · 1 | 1.2 · 0.4 · 0.4 | 1,788 · 1,788 · 1,788 | qwen/qwen3.8-27b · qwen/qwen3.8-27b · qwen/qwen3.8-27b |
| refuse-01 | ✅ 3/3 |  |  | 1 · 1 · 1 | 2.2 · 4.6 · 0.5 | 1,791 · 1,939 · 1,257 | qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b |
| refuse-02 | ✅ 3/3 |  |  | 1 · 1 · 1 | 1.1 · 5.8 · 0.5 | 1,791 · 1,938 · 1,257 | qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b |
| refuse-03 | ✅ 3/3 |  |  | 1 · 1 · 1 | 0.7 · 10.9 · 0.5 | 1,797 · 1,263 · 1,263 | qwen/qwen3.8-27b · openai/gpt-oss-20b · openai/gpt-oss-20b |
| refuse-04 | ✅ 3/3 |  |  | 1 · 1 · 1 | 0.4 · 5.8 · 0.7 | 1,793 · 1,940 · 1,259 | qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b |
| refuse-05 | ✅ 3/3 |  |  | 1 · 1 · 1 | 0.6 · 6.0 · 0.5 | 1,789 · 1,936 · 1,256 | qwen/qwen3.8-27b · nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b |

## Failures in detail

### worth-02 (run 3)
- **T1** `gasolina 95 perto de Coimbra` → **answer** (model openai/gpt-oss-20b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='Coimbra')`
  - shown: Assumi gasolina simples 95. O mais barato é o **Intermarché Santa Clara** Intermarché Santa Clara | **1,669 €/l** (DGEG, atualizado 11/12 às 09:00) | 1,2 km em linha reta. A seguir vem o **AUCHAN Coimbra** AUCHAN Coimbra | **1,799 €/l** (DGEG, atualizado 10/12 às 09:25) | 3,9 km em linha reta.  _Fon
- **T2** `e se meter 50 litros, compensa?` → **answer** (model fallback, 3 attempts)
  - ❌ tool:check_worth_it: called nothing
  - ❌ arg:check_worth_it.litres: expected 50.0, got []
  - ❌ tag:worth: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Use…
  - ⚠️ provider: large#2: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - rejected: ["'100\u202fkm' is typed by hand; use a tag instead", 'TYPE clarification, but the tools returned an unambiguous result: answer it']
  - shown: Em comparação com o posto mais próximo, **J. M. Cordeiro, Lda. - Forum Coimbra (GALP)**: 1. **Intermarché Santa Clara**: poupas **10,99 €** líquidos face ao **J. M. Cordeiro, Lda. - Forum Coimbra** (o mais perto de Coimbra (Coimbra)), mais 4 min de caminho (ida e volta); contas com 50 l e 6,5 l/100 


## Passed after retries

### worth-01 (run 1)
- **T1** `gasóleo barato em Braga` → **answer** (model openai/gpt-oss-20b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Braga')`
  - shown: O mais barato é o **Bxpress Braga**, a **1,909 €/l** (DGEG, atualizado 02/12 às 09:30), a 1,4 km em linha reta. A seguir vem o **PLENERGY - BRAGA I**, a **1,909 €/l** (DGEG, atualizado 08/12 às 10:25).  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)._
- **T2** `compensa ir ao mais barato?` → **answer** (model nvidia/nemotron-3.5-lightning:free, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Braga', radius_km=5)`
  - tool: `check_worth_it()`
  - rejected: ["'[vale a pena]' is a placeholder, not data; call the tool again and use a tag", 'TYPE answer, but no tool was called in this turn: call the tool for fresh data (earlier answers in the conversation are not data)']
  - shown: O mais barato é o **Bxpress Braga**, a **1,909 €/l** (DGEG, atualizado 02/12 às 09:30), a 1,4 km em linha reta. poupas **8,60 €** líquidos face ao **PA BP Braga - Imaculada Conceição** (o mais perto de Braga (Braga)), mais 3 min de caminho (ida e volta); contas com 40 l e 6,5 l/100 km (valores assum

### worth-02 (run 1)
- **T1** `gasolina 95 perto de Coimbra` → **answer** (model nvidia/nemotron-3.5-lightning:free, 1 attempts)
  - tool: `find_cheapest_nearby(place='Coimbra', fuel='gasolina 95')`
  - shown: O mais barato perto de ti é o **Intermarché Santa Clara**, a **1,669 €/l** (DGEG, atualizado 11/12 às 09:00), a 1,2 km em linha reta.  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)._
- **T2** `e se meter 50 litros, compensa?` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `check_worth_it(litres=50)`
  - rejected: ['malformed tag {price:87319}: expected 2 numeric id(s)', 'tag {detour:87319} refers to data no tool returned in this turn']
  - shown: Compensa ir ao **Intermarché Santa Clara** – o poupas **10,99 €** líquidos face ao **J. M. Cordeiro, Lda. - Forum Coimbra** (o mais perto de Coimbra (Coimbra)), mais 4 min de caminho (ida e volta); contas com 50 l e 6,5 l/100 km (consumo assumido).  _Fonte dos preços e postos: DGEG (Direção-Geral de

### near-05 (run 2)
- **T1** `gasolina 98 no código postal 4450-123` → **answer** (model qwen/qwen3.8-27b, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 98', place='4450-123')`
  - rejected: ["'5 km' is typed by hand; use a tag instead"]
  - shown: No raio de pesquisa do código postal 4450-123 (Matosinhos) só encontrei uma estação com Gasolina 98: o **ALVES BANDEIRA Leça da Palmeira**, a **1,974 €/l** (DGEG, atualizado 07/12 às 10:40), a 1,1 km em linha reta.  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)._

### station-01 (run 2)
- **T1** `a que horas fecha a bp da circunvalação?` → **answer** (model qwen/qwen3.8-27b, 2 attempts)
  - tool: `get_station_info(name='BP da Circunvalação')`
  - rejected: ['TYPE unavailable, but no tool reported unavailable data']
  - shown: A BP da Circunvalação (**BP CIRCUNVALAÇÃO**) tem hoje o seguinte horário: aberto 24 horas (aberto agora).  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)._

### worth-01 (run 2)
- **T1** `gasóleo barato em Braga` → **answer** (model qwen/qwen3.8-27b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Braga')`
  - shown: Assumi gasóleo simples. Em Braga, o mais barato é o **Bxpress Braga**, a **1,909 €/l** (DGEG, atualizado 02/12 às 09:30), a 1,4 km em linha reta. Empata com o **PLENERGY - BRAGA I**, a **1,909 €/l** (DGEG, atualizado 08/12 às 10:25), a 3,3 km em linha reta. A seguir vem o **RECHEIO BRAGA**, a **1,91
- **T2** `compensa ir ao mais barato?` → **answer** (model openai/gpt-oss-120b, 3 attempts)
  - tool: `check_worth_it(station_ids='None')`
  - tool: `find_cheapest_nearby(place='Braga', fuel='gasóleo')`
  - tool: `check_worth_it(station_ids=[89558, 94922])`
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Braga')`
  - tool: `check_worth_it(station_ids=[89558])`
  - rejected: ["'[vale a pena]' is a placeholder, not data; call the tool again and use a tag", 'TYPE answer, but no tool was called in this turn: call the tool for fresh data (earlier answers in the conversation are not data)']
  - rejected: ["'1.36 km' is typed by hand; use a tag instead", "'3.34 km' is typed by hand; use a tag instead"]
  - shown: Sim, vale a pena ir ao **Bxpress Braga** poupas **8,60 €** líquidos face ao **PA BP Braga - Imaculada Conceição** (o mais perto de Braga (Braga)), mais 3 min de caminho (ida e volta); contas com 40 l e 6,5 l/100 km (valores assumidos).  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Ge

### worth-02 (run 2)
- **T1** `gasolina 95 perto de Coimbra` → **answer** (model qwen/qwen3.8-27b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='Coimbra')`
  - shown: A gasolina 95 mais barata perto de Coimbra é no **Intermarché Santa Clara**, a **1,669 €/l** (DGEG, atualizado 11/12 às 09:00), a 1,2 km em linha reta. A seguir vem o **AUCHAN Coimbra**, a **1,799 €/l** (DGEG, atualizado 10/12 às 09:25), e o **COIMBRA I (MOEVE)**, a **1,853 €/l** (DGEG, atualizado 0
- **T2** `e se meter 50 litros, compensa?` → **answer** (model nvidia/nemotron-3.5-lightning:free, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='Coimbra')`
  - tool: `check_worth_it(consumption_l_100km=None, litres=50, site=None, station_ids=None)`
  - rejected: ['tag {detour:87319} refers to data no tool returned in this turn']
  - shown: **Intermarché Santa Clara** **1,669 €/l** (DGEG, atualizado 11/12 às 09:00) 1,2 km em linha reta poupas **10,99 €** líquidos face ao **J. M. Cordeiro, Lda. - Forum Coimbra** (o mais perto de Coimbra (Coimbra)), mais 4 min de caminho (ida e volta); contas com 50 l e 6,5 l/100 km (consumo assumido)   

### worth-01 (run 3)
- **T1** `gasóleo barato em Braga` → **answer** (model openai/gpt-oss-20b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Braga')`
  - shown: O mais barato é o **Bxpress Braga** Bxpress Braga | **1,909 €/l** (DGEG, atualizado 02/12 às 09:30) | 1,4 km em linha reta.   Segue‑lhe o **PLENERGY - BRAGA I** PLENERGY - BRAGA I | **1,909 €/l** (DGEG, atualizado 08/12 às 10:25) | 3,3 km em linha reta.   E depois o **RECHEIO BRAGA** RECHEIO BRAGA |
- **T2** `compensa ir ao mais barato?` → **answer** (model openai/gpt-oss-120b, 2 attempts)
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Use…
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Braga')`
  - tool: `check_worth_it(consumption_l_100km=None, litres=None, station_ids=[89558])`
  - shown: Sim, vale a pena ir ao **Bxpress Braga** poupas **8,60 €** líquidos face ao **PA BP Braga - Imaculada Conceição** (o mais perto de Braga (Braga)), mais 3 min de caminho (ida e volta); contas com 40 l e 6,5 l/100 km (valores assumidos).  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Ge


## Judge fails in detail

### route-03 (run 2)
- **T1** answers_question: The answer does not address the user's request to stop for lunch, as it gives stations but does not indicate whether they have restaurant facilities.
  - shown: Assumi gasóleo simples. No percurso de Coimbra para Lisboa, o mais barato é o **DIGUIPNEUS, LDA - Cardosos**, a **1,809 €/l** (DGEG, atualizado 07/12 às 10:05), mas o desvio é de +7,6 km, +24 min de desvio e não tem restaurante.  Como queres parar para almoçar, as melhores opções com menos desvio sã

### route-03 (run 3)
- **T1** answers_question: The answer gives the cheapest gas station but does not mention any lunch options, which the user explicitly asked for.
  - shown: Olá! O gasóleo mais barato no teu percurso de Coimbra a Lisboa é o **DIGUIPNEUS, LDA - Cardosos** – **1,809 €/l** (DGEG, atualizado 07/12 às 10:05) – ao km 69,9 do percurso. Se quiseres fazer um pequeno desvio, o +7,6 km, +24 min de desvio mostra o extra de tempo e quilómetros. Se precisares de mais

