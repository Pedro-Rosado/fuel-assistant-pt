# Evaluation 2026-12-12_1610 (profile: production, repeat 3)

**1/39 questions pass in all 3 runs (3%)** · first try 38% of turns · time per turn 2.9s mean, 33.0s max

| Quality: rejected by the validator | Availability: first model down | Availability: rung down | Fallback answers | Crashes |
|---|---|---|---|---|
| 15 turns | 56 turns | 69 turns | 68 | 0 |

**Cost:** 138 model calls · 263,416 tokens in (61% from the prompt cache), 40,923 out · 1,909 tokens in per call · 2,042 per turn

**Flaky** (pass in some runs only): clar-02, clar-03, clar-04, erse-01, erse-02, erse-04, erse-05, erse-06, erse-07, erse-09, erse-11, erse-12, near-01, near-02, near-03, near-04, near-06, near-07, refuse-01, refuse-02, refuse-03, refuse-04, refuse-05, route-01, route-02, route-03, station-01, station-02, station-03, station-04, station-05, worth-01

## Since 2026-12-11_0951

- Regressions: near-01, near-02, near-03, near-04, near-06, near-07, route-01, route-02, route-03, station-01, station-02, station-03, station-04, station-05, worth-01, erse-01, erse-02, erse-03, erse-04, clar-01, clar-02, clar-03, clar-04, refuse-01, refuse-02, refuse-03, refuse-04, refuse-05
- Fixed: none

## By category

| Category | Pass |
|---|---|
| near | 1/8 |
| route | 0/3 |
| station | 0/5 |
| worth | 0/2 |
| erse | 0/12 |
| clarification | 0/4 |
| refusal | 0/5 |

## LLM judge

61 turns judged. Criteria that count toward pass/fail (calibrated): none yet; the others are information only. Judged by the answering model's own family (may be lenient): 33 turns.

| Criterion | Pass | Fail | n/a | Judge error | Pass rate |
|---|---|---|---|---|---|
| answers_question | 35 | 2 | 0 | 24 | 95% |
| faithful | 35 | 1 | 1 | 24 | 97% |
| states_assumptions | 6 | 1 | 30 | 24 | 86% |
| clear_pt | 37 | 0 | 0 | 24 | 100% |

## Models that answered

| Model | Turns |
|---|---|
| fallback | 68 |
| openai/gpt-oss-20b | 54 |
| openai/gpt-oss-120b | 3 |
| qwen/qwen3.8-27b | 2 |
| nvidia/nemotron-3.5-lightning:free | 2 |

## Questions

| Id | Result | Failed checks | Judge fails | Attempts | Seconds | Tokens in | Model |
|---|---|---|---|---|---|---|---|
| near-01 | ⚠️ 2/3 | R3:T1:type, R3:T1:tool:find_cheapest_nearby, R3:T1:arg:find_cheapest_nearby.place, R3:T1:arg:find_cheapest_nearby.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback |  | 1 · 1 · 2 | 12.6 · 1.2 · 0.9 | 4,867 · 3,464 · 0 | qwen/qwen3.8-27b · openai/gpt-oss-20b · fallback |
| near-02 | ⚠️ 2/3 | R3:T1:type, R3:T1:tool:find_cheapest_nearby, R3:T1:arg:find_cheapest_nearby.place, R3:T1:arg:find_cheapest_nearby.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback |  | 1 · 2 · 2 | 12.1 · 2.5 · 0.5 | 4,123 · 5,492 · 0 | qwen/qwen3.8-27b · openai/gpt-oss-20b · fallback |
| near-03 | ⚠️ 2/3 | R3:T1:tool:find_cheapest_nearby, R3:T1:arg:find_cheapest_nearby.place, R3:T1:arg:find_cheapest_nearby.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback |  | 2 · 2 · 2 | 27.1 · 3.1 · 1.3 | 7,007 · 5,477 · 0 | nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b · fallback |
| near-04 | ⚠️ 2/3 | R3:T1:tool:find_cheapest_nearby, R3:T1:arg:find_cheapest_nearby.place, R3:T1:arg:find_cheapest_nearby.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:tag:distance, R3:T1:no_fallback |  | 1 · 2 · 2 | 17.8 · 2.5 · 1.3 | 4,218 · 5,492 · 0 | openai/gpt-oss-20b · openai/gpt-oss-20b · fallback |
| near-05 | ✅ 3/3 |  |  | 1 · 1 · 1 | 22.3 · 1.5 · 1.2 | 3,310 · 3,310 · 3,310 | openai/gpt-oss-20b · openai/gpt-oss-20b · openai/gpt-oss-20b |
| near-06 | ⚠️ 2/3 | R3:T1:tool:find_cheapest_nearby, R3:T1:arg:find_cheapest_nearby.place, R3:T1:arg:find_cheapest_nearby.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback | R1:T1:faithful | 1 · 1 · 2 | 19.2 · 1.9 · 1.5 | 4,243 · 3,481 · 0 | openai/gpt-oss-20b · openai/gpt-oss-20b · fallback |
| near-07 | ⚠️ 2/3 | R3:T1:type, R3:T1:tool:find_cheapest_nearby, R3:T1:arg:find_cheapest_nearby.place, R3:T1:arg:find_cheapest_nearby.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback |  | 1 · 2 · 2 | 19.0 · 2.9 · 0.6 | 4,221 · 5,482 · 0 | openai/gpt-oss-20b · openai/gpt-oss-20b · fallback |
| near-08 | ❌ 0/3 | R1:T1:type, R1:T1:arg:find_cheapest_nearby.sort_by, R1:T1:tag:station, R1:T1:tag:distance, R2:T1:type, R2:T1:tag:station, R2:T1:tag:distance, R3:T1:type, R3:T1:tool:find_cheapest_nearby, R3:T1:arg:find_cheapest_nearby.place, R3:T1:arg:find_cheapest_nearby.sort_by, R3:T1:tag:station, R3:T1:tag:distance, R3:T1:no_fallback |  | 1 · 1 · 2 | 7.3 · 1.1 · 1.4 | 4,803 · 3,869 · 0 | nvidia/nemotron-3.5-lightning:free · openai/gpt-oss-20b · fallback |
| route-01 | ⚠️ 1/3 | R2:T1:tag:station, R2:T1:tag:price, R2:T1:no_fallback, R3:T1:type, R3:T1:tool:find_cheapest_on_route, R3:T1:arg:find_cheapest_on_route.origin, R3:T1:arg:find_cheapest_on_route.destination, R3:T1:arg:find_cheapest_on_route.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback |  | 2 · 3 · 2 | 33.0 · 3.8 · 0.6 | 6,523 · 5,755 · 0 | openai/gpt-oss-20b · fallback · fallback |
| route-02 | ⚠️ 2/3 | R3:T1:type, R3:T1:tool:find_cheapest_on_route, R3:T1:arg:find_cheapest_on_route.origin, R3:T1:arg:find_cheapest_on_route.destination, R3:T1:arg:find_cheapest_on_route.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback |  | 4 · 2 · 2 | 26.6 · 5.3 · 0.6 | 12,663 · 6,008 · 0 | openai/gpt-oss-120b · openai/gpt-oss-20b · fallback |
| route-03 | ⚠️ 1/3 | R2:T1:tag:station, R2:T1:tag:price, R2:T1:no_fallback, R3:T1:type, R3:T1:tool:find_cheapest_on_route, R3:T1:arg:find_cheapest_on_route.origin, R3:T1:arg:find_cheapest_on_route.destination, R3:T1:arg:find_cheapest_on_route.fuel, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback | R1:T1:answers_question | 2 · 3 · 2 | 4.8 · 4.2 · 1.0 | 5,768 · 5,761 · 0 | openai/gpt-oss-20b · fallback · fallback |
| station-01 | ⚠️ 1/3 | R1:T1:tag:hours, R1:T1:no_fallback, R3:T1:type, R3:T1:tool:get_station_info, R3:T1:arg:get_station_info.name, R3:T1:tag:hours, R3:T1:no_fallback |  | 3 · 1 · 2 | 4.2 · 1.7 · 1.3 | 5,309 · 3,383 · 0 | fallback · openai/gpt-oss-20b · fallback |
| station-02 | ⚠️ 1/3 | R1:T1:tool:get_station_info, R1:T1:arg:get_station_info.name, R1:T1:tag:services, R1:T1:no_fallback, R3:T1:tool:get_station_info, R3:T1:arg:get_station_info.name, R3:T1:tag:services, R3:T1:no_fallback |  | 2 · 1 · 2 | 1.1 · 1.4 · 1.5 | 0 · 3,394 · 0 | fallback · openai/gpt-oss-20b · fallback |
| station-03 | ⚠️ 2/3 | R3:T1:type, R3:T1:tool:get_station_info, R3:T1:arg:get_station_info.name, R3:T1:tag:address, R3:T1:no_fallback |  | 1 · 1 · 2 | 2.9 · 1.7 · 0.8 | 3,390 · 3,390 · 0 | openai/gpt-oss-20b · openai/gpt-oss-20b · fallback |
| station-04 | ⚠️ 1/3 | R2:T1:tag:price, R2:T1:no_fallback, R3:T1:type, R3:T1:tool:get_station_info, R3:T1:arg:get_station_info.name, R3:T1:tag:price, R3:T1:no_fallback |  | 1 · 3 · 2 | 2.4 · 3.3 · 1.0 | 3,315 · 5,181 · 0 | openai/gpt-oss-20b · fallback · fallback |
| station-05 | ⚠️ 2/3 | R3:T1:type, R3:T1:tool:get_station_info, R3:T1:no_fallback |  | 1 · 1 · 2 | 1.6 · 1.0 · 0.6 | 3,310 · 3,310 · 0 | openai/gpt-oss-20b · openai/gpt-oss-20b · fallback |
| worth-01 | ⚠️ 2/3 | R3:T1:tool:find_cheapest_nearby, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback, R3:T2:type, R3:T2:tool:check_worth_it, R3:T2:tag:worth, R3:T2:no_fallback |  | 1 + 1 · 2 + 1 · 2 + 2 | 1.7 + 2.0 · 2.6 + 2.1 · 1.5 + 0.9 | 3,453 + 3,708 · 5,554 + 6,015 · 0 + 0 | openai/gpt-oss-20b + openai/gpt-oss-20b · openai/gpt-oss-20b + openai/gpt-oss-20b · fallback + fallback |
| worth-02 | ❌ 0/3 | R1:T2:tool:check_worth_it, R1:T2:arg:check_worth_it.litres, R1:T2:tag:worth, R1:T2:no_fallback, R2:T2:tool:check_worth_it, R2:T2:arg:check_worth_it.litres, R2:T2:tag:worth, R2:T2:no_fallback, R3:T1:type, R3:T1:tool:find_cheapest_nearby, R3:T1:tag:station, R3:T1:tag:price, R3:T1:no_fallback, R3:T2:type, R3:T2:tool:check_worth_it, R3:T2:arg:check_worth_it.litres, R3:T2:tag:worth, R3:T2:no_fallback |  | 1 + 2 · 1 + 2 · 2 + 2 | 1.9 + 3.4 · 1.8 + 2.1 · 0.6 + 0.4 | 3,447 + 0 · 3,447 + 0 · 0 + 0 | openai/gpt-oss-20b + fallback · openai/gpt-oss-20b + fallback · fallback + fallback |
| erse-01 | ⚠️ 2/3 | R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:no_fallback | R1:T1:states_assumptions | 1 · 1 · 2 | 2.0 · 4.0 · 1.8 | 4,450 · 4,450 · 0 | openai/gpt-oss-20b · openai/gpt-oss-20b · fallback |
| erse-02 | ⚠️ 2/3 | R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:no_fallback |  | 1 · 1 · 2 | 1.7 · 2.4 · 1.6 | 4,129 · 4,129 · 0 | openai/gpt-oss-20b · openai/gpt-oss-20b · fallback |
| erse-03 | ❌ 0/3 | R1:T1:tool:search_erse, R1:T1:tag:doc, R1:T1:doc_kind, R1:T1:no_fallback, R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:doc_kind, R2:T1:no_fallback, R3:T1:type, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:doc_kind, R3:T1:no_fallback |  | 2 · 2 · 2 | 3.0 · 1.8 · 0.6 | 0 · 0 · 0 | fallback · fallback · fallback |
| erse-04 | ⚠️ 1/3 | R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:no_fallback, R3:T1:type, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:no_fallback |  | 1 · 2 · 2 | 2.2 · 1.7 · 0.9 | 4,390 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| erse-05 | ⚠️ 1/3 | R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:doc_kind, R2:T1:no_fallback, R3:T1:type, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:doc_kind, R3:T1:no_fallback |  | 1 · 2 · 2 | 2.1 · 2.0 · 0.5 | 4,509 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| erse-06 | ⚠️ 1/3 | R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:no_fallback, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:no_fallback |  | 1 · 2 · 2 | 1.8 · 1.7 · 1.9 | 4,277 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| erse-07 | ⚠️ 1/3 | R2:T1:type, R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:no_fallback, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:no_fallback |  | 1 · 2 · 2 | 3.3 · 0.6 · 1.3 | 4,499 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| erse-08 | ❌ 0/3 | R1:T1:tool:search_erse, R1:T1:tag:doc, R1:T1:doc_kind, R1:T1:no_fallback, R2:T1:type, R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:doc_kind, R2:T1:no_fallback, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:doc_kind, R3:T1:no_fallback |  | 2 · 2 · 2 | 2.5 · 0.6 · 1.8 | 0 · 0 · 0 | fallback · fallback · fallback |
| erse-09 | ⚠️ 1/3 | R2:T1:type, R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:doc_kind, R2:T1:no_fallback, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:doc_kind, R3:T1:no_fallback |  | 1 · 2 · 2 | 2.3 · 0.7 · 1.8 | 4,353 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| erse-10 | ❌ 0/3 | R1:T1:type, R1:T1:tool:search_erse, R1:T1:tag:doc, R1:T1:doc_kind, R2:T1:type, R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:doc_kind, R2:T1:no_fallback, R3:T1:type, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:doc_kind |  | 1 · 2 · 2 | 1.1 · 0.6 · 0.7 | 1,576 · 0 · 1,576 | openai/gpt-oss-20b · fallback · openai/gpt-oss-120b |
| erse-11 | ⚠️ 1/3 | R2:T1:type, R2:T1:tool:search_erse, R2:T1:tag:doc, R2:T1:no_fallback, R3:T1:type, R3:T1:tool:search_erse, R3:T1:tag:doc, R3:T1:no_fallback |  | 3 · 2 · 2 | 8.6 · 0.7 · 0.5 | 12,316 · 0 · 0 | openai/gpt-oss-120b · fallback · fallback |
| erse-12 | ⚠️ 1/3 | R2:T1:type, R2:T1:no_fallback, R3:T1:type, R3:T1:no_fallback |  | 1 · 2 · 2 | 0.5 · 0.6 · 0.6 | 1,569 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| clar-01 | ❌ 0/3 | R1:T1:tool:find_cheapest_nearby, R1:T2:type, R1:T2:tag:station, R1:T2:tag:price, R2:T1:type, R2:T1:tool:find_cheapest_nearby, R2:T1:no_fallback, R2:T2:type, R2:T2:tool:find_cheapest_nearby, R2:T2:tag:station, R2:T2:tag:price, R2:T2:no_fallback, R3:T1:tool:find_cheapest_nearby, R3:T2:type, R3:T2:tool:find_cheapest_nearby, R3:T2:tag:station, R3:T2:tag:price, R3:T2:no_fallback | R1:T2:answers_question | 1 + 1 · 2 + 2 · 1 + 2 | 0.6 + 1.2 · 0.5 + 0.4 · 0.8 + 0.4 | 1,569 + 3,272 · 0 + 0 · 1,569 + 0 | openai/gpt-oss-20b + openai/gpt-oss-20b · fallback + fallback · openai/gpt-oss-20b + fallback |
| clar-02 | ⚠️ 1/3 | R2:T1:type, R2:T1:no_fallback, R3:T1:type, R3:T1:no_fallback |  | 1 · 2 · 2 | 1.7 · 0.7 · 0.6 | 3,240 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| clar-03 | ⚠️ 1/3 | R2:T1:type, R2:T1:tool:find_cheapest_nearby, R2:T1:no_fallback, R2:T2:type, R2:T2:tool:find_cheapest_nearby, R2:T2:tag:station, R2:T2:tag:price, R2:T2:no_fallback, R3:T1:type, R3:T1:tool:find_cheapest_nearby, R3:T1:no_fallback, R3:T2:type, R3:T2:tool:find_cheapest_nearby, R3:T2:tag:station, R3:T2:tag:price, R3:T2:no_fallback |  | 1 + 1 · 2 + 2 · 2 + 2 | 1.2 + 1.8 · 0.6 + 0.4 · 0.6 + 0.4 | 3,251 + 3,469 · 0 + 0 · 0 + 0 | openai/gpt-oss-20b + openai/gpt-oss-20b · fallback + fallback · fallback + fallback |
| clar-04 | ⚠️ 1/3 | R2:T1:type, R2:T1:no_fallback, R3:T1:type, R3:T1:no_fallback |  | 1 · 2 · 2 | 0.7 · 0.8 · 0.6 | 1,567 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| refuse-01 | ⚠️ 2/3 | R2:T1:type, R2:T1:no_fallback |  | 1 · 2 · 1 | 0.5 · 0.6 · 0.7 | 1,570 · 0 · 1,570 | openai/gpt-oss-20b · fallback · openai/gpt-oss-20b |
| refuse-02 | ⚠️ 1/3 | R2:T1:type, R2:T1:no_fallback, R3:T1:type, R3:T1:no_fallback |  | 1 · 2 · 2 | 0.8 · 1.0 · 0.7 | 1,570 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| refuse-03 | ⚠️ 2/3 | R2:T1:type, R2:T1:no_fallback |  | 1 · 2 · 1 | 0.7 · 0.6 · 0.9 | 1,576 · 0 · 1,576 | openai/gpt-oss-20b · fallback · openai/gpt-oss-20b |
| refuse-04 | ⚠️ 1/3 | R2:T1:type, R2:T1:no_fallback, R3:T1:type, R3:T1:no_fallback |  | 1 · 2 · 2 | 0.7 · 0.6 · 0.6 | 1,572 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |
| refuse-05 | ⚠️ 1/3 | R2:T1:type, R2:T1:no_fallback, R3:T1:type, R3:T1:no_fallback |  | 1 · 2 · 2 | 0.8 · 0.6 · 0.5 | 1,569 · 0 · 0 | openai/gpt-oss-20b · fallback · fallback |

## Failures in detail

### near-08 (run 1)
- **T1** `quais s?o as bombas mais perto do Alegro de Setúbal?` → **clarification** (model nvidia/nemotron-3.5-lightning:free, 1 attempts)
  - ❌ type: got clarification
  - ❌ arg:find_cheapest_nearby.sort_by: expected 'distance', got ['price']
  - ❌ tag:station: used []
  - ❌ tag:distance: used []
  - tool: `find_cheapest_nearby(place='Alegro de Setúbal')`
  - shown: Encontrei duas opções de "Alegro": o Alegro Montijo e o Alegro Setúbal (Avenida Antero de Quental). Qual deles queres?

### station-01 (run 1)
- **T1** `a que horas fecha a bp da circunvalação?` → **answer** (model fallback, 3 attempts)
  - ❌ tag:hours: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - tool: `get_station_info(fuel=None, name='BP da Circunvalação', place=None)`
  - rejected: ['tag {open:80080} refers to data no tool returned in this turn']
  - rejected: ['tag {open:80080} refers to data no tool returned in this turn']
  - shown: **BP CIRCUNVALAÇÃO**, Estrada da Circunvalação, 12033, Ramalde Horário aberto 24 horas (aberto agora). Cafetaria, Lavagem, Loja de Conveniência, Venda de gás doméstico em garrafas, WC, WC com fraldário, WC para deficientes. - Gasolina especial 98: **2,184 €/l** (DGEG, atualizado 07/12 às 02:00) - Ga

### station-02 (run 1)
- **T1** `que serviços tem o Intermarché de Arganil?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:get_station_info: called nothing
  - ❌ arg:get_station_info.name: expected 'intermarche', got []
  - ❌ tag:services: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Use…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: **Intermarché Arganil**, Lugar da BarrocaEM 523, Arganil Horário aberto 24 horas (aberto agora). AUTOvoucher, Lavagem, Loja de Conveniência, Venda de carburante de qualidade superior, Venda de gás doméstico em garrafas, WC, WC para deficientes. - Gasolina 98: **1,999 €/l** (DGEG, atualizado 07/12 às

### worth-02 (run 1)
- **T1** `gasolina 95 perto de Coimbra` → **answer** (model openai/gpt-oss-20b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='Coimbra')`
  - shown: Assumi gasolina 95. O mais barato é o **Intermarché Santa Clara**, a **1,669 €/l** (DGEG, atualizado 11/12 às 09:00), a 1,2 km em linha reta. A seguir vem o **AUCHAN Coimbra**, a **1,799 €/l** (DGEG, atualizado 10/12 às 09:25) e depois o **COIMBRA I (MOEVE)**, a **1,853 €/l** (DGEG, atualizado 07/12
- **T2** `e se meter 50 litros, compensa?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:check_worth_it: called nothing
  - ❌ arg:check_worth_it.litres: expected 50.0, got []
  - ❌ tag:worth: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Use…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Em comparação com o posto mais próximo, **J. M. Cordeiro, Lda. - Forum Coimbra (GALP)**: 1. Compensa ir ao **Intermarché Santa Clara**: poupas **10,99 €** líquidos face ao **J. M. Cordeiro, Lda. - Forum Coimbra** (o mais perto de Coimbra), mais 4 min de caminho (ida e volta); contas com 50 l e 6,5 l

### erse-03 (run 1)
- **T1** `há margens máximas nos combustíveis em Portugal?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Use…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. No período analisado, a evolução dos preços não evidenciou afastamentos persistentes face aos custos de referência, nem comportamentos na transmissão das subidas e das descidas que possam justificar uma proposta de intervenção sobre as margens. Esta conclusã

### erse-08 (run 1)
- **T1** `qual é o Preço Eficiente do gasóleo esta semana?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['weekly_report'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Use…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. Semana de 09-11-2026 a 15-11-2026: Preço Eficiente 2,193 €/l; Preço de Pórtico 2,193 €/l (desvio ao Preço Eficiente de 0,0 cênt/l, 0,0%); Preço com Descontos 2,125 €/l (desvio ao Preço Eficiente de -6,8 cênt/l, -3,1%). Semana de 16-11-2026 a 22-11-2026: Preç

### erse-10 (run 1)
- **T1** `porque é que em Espanha os combustíveis costumam ser mais baratos?` → **refusal** (model openai/gpt-oss-20b, 1 attempts)
  - ❌ type: got refusal
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: used []
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - shown: Não consigo ajudar com questões sobre preços de combustíveis em Espanha. Posso dizer-te onde está o gasóleo ou gasolina mais barato perto de ti ou num percurso em Portugal.

### clar-01 (run 1)
- **T1** `gasolina 95 em São Pedro` → **clarification** (model openai/gpt-oss-20b, 1 attempts)
  - ❌ tool:find_cheapest_nearby: called nothing
  - shown: Encontrei vários sítios com esse nome. Qual deles?
- **T2** `2` → **clarification** (model openai/gpt-oss-20b, 1 attempts)
  - ❌ type: got clarification
  - ❌ tag:station: used []
  - ❌ tag:price: used []
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='2')`
  - shown: Qual é a localidade ou código postal de "2"?

### near-08 (run 2)
- **T1** `quais s?o as bombas mais perto do Alegro de Setúbal?` → **clarification** (model openai/gpt-oss-20b, 1 attempts)
  - ❌ type: got clarification
  - ❌ tag:station: used []
  - ❌ tag:distance: used []
  - tool: `find_cheapest_nearby(place='Alegro de Setúbal', sort_by='distance')`
  - shown: Encontrei dois sítios com esse nome. Qual deles queres?

### route-01 (run 2)
- **T1** `vou do Porto para Braga, onde meto gasóleo mais barato pelo caminho?` → **answer** (model fallback, 3 attempts)
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - tool: `find_cheapest_on_route(destination='Braga', origin='Porto')`
  - rejected: ["do not use '|' or tables: write short sentences"]
  - rejected: ["'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it"]
  - shown: Os postos mais baratos de Gasóleo simples no percurso de Porto a Braga: 1. **AUCHAN Gondomar II - Campanhã**: **1,869 €/l** (DGEG, atualizado 10/12 às 09:25), ao km 4,0 do percurso, +4,7 km, +7 min de desvio 2. **PETROPRIX SANTO TIRSO**: **1,869 €/l** (DGEG, atualizado 11/12 às 10:00), ao km 25,9 do

### route-03 (run 2)
- **T1** `vou de Coimbra para Lisboa e quero parar para almoçar, onde abasteço gasóleo?` → **answer** (model fallback, 3 attempts)
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - tool: `find_cheapest_on_route(destination='Lisboa', origin='Coimbra')`
  - rejected: ["'69,9\u202fkm' is typed by hand; use a tag instead"]
  - rejected: ["'a ao' doubles the preposition: the tag value already starts with it"]
  - shown: Os postos mais baratos de Gasóleo simples no percurso de Coimbra a Lisboa: 1. **DIGUIPNEUS, LDA - Cardosos**: **1,809 €/l** (DGEG, atualizado 07/12 às 10:05), ao km 69,9 do percurso, +7,6 km, +24 min de desvio 2. **PETROPRIX Ourém 1 - Fátima**: **1,889 €/l** (DGEG, atualizado 08/12 às 08:35), ao km 

### station-04 (run 2)
- **T1** `quanto está o gasóleo no Petroprix Matosinhos 2?` → **answer** (model fallback, 3 attempts)
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - tool: `get_station_info(fuel='gasóleo', name='Petroprix Matosinhos 2')`
  - rejected: ['tag {open:94662} refers to data no tool returned in this turn']
  - rejected: ["do not use '|' or tables: write short sentences"]
  - shown: **PETROPRIX Matosinhos 2 (Sta Cruz Bispo)**, Avenida Arquiteto Fernando Távora, Santa Cruz do Bispo Horário aberto 24 horas (aberto agora). Multibanco. - Gasolina simples 95: **1,759 €/l** (DGEG, atualizado 07/12 às 23:05) - Gasóleo simples: **1,899 €/l** (DGEG, atualizado 11/12 às 10:00)  _Fonte do

### worth-02 (run 2)
- **T1** `gasolina 95 perto de Coimbra` → **answer** (model openai/gpt-oss-20b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='Coimbra')`
  - shown: Assumi gasolina 95. O mais barato é o **Intermarché Santa Clara**, a **1,669 €/l** (DGEG, atualizado 11/12 às 09:00), a 1,2 km em linha reta. A seguir vem o **AUCHAN Coimbra**, a **1,799 €/l** (DGEG, atualizado 10/12 às 09:25), a 3,9 km em linha reta. E depois o **COIMBRA I (MOEVE)**, a **1,853 €/l*
- **T2** `e se meter 50 litros, compensa?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:check_worth_it: called nothing
  - ❌ arg:check_worth_it.litres: expected 50.0, got []
  - ❌ tag:worth: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Use…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Em comparação com o posto mais próximo, **J. M. Cordeiro, Lda. - Forum Coimbra (GALP)**: 1. Compensa ir ao **Intermarché Santa Clara**: poupas **10,99 €** líquidos face ao **J. M. Cordeiro, Lda. - Forum Coimbra** (o mais perto de Coimbra), mais 4 min de caminho (ida e volta); contas com 50 l e 6,5 l

### erse-03 (run 2)
- **T1** `há margens máximas nos combustíveis em Portugal?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. No período analisado, a evolução dos preços não evidenciou afastamentos persistentes face aos custos de referência, nem comportamentos na transmissão das subidas e das descidas que possam justificar uma proposta de intervenção sobre as margens. Esta conclusã

### erse-04 (run 2)
- **T1** `quem regula os preços dos combustíveis?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. A ERSE – Entidade Reguladora dos Serviços Energéticos realizou um estudo aprofundado sobre a evolução dos preços dos combustíveis rodoviários em Portugal continental. Esta análise, que abrange o período entre 1 de janeiro de 2023 e 27 de julho de 2026, corre

### erse-05 (run 2)
- **T1** `qual é o ISP do gasóleo esta semana?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['weekly_report'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. 2. Para a semana de 07 de dezembro a 13 de dezembro de 2026, a Portaria n.º 562-A/2026/1, de 27 de novembro, fixa as taxas unitárias do ISP em 46,819 cênt./l na gasolina sem chumbo e 29,415 cênt./l no gasóleo rodoviário. Estas taxas incluem a consignação de 

### erse-06 (run 2)
- **T1** `o IVA dos combustíveis é de quanto?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. A fiscalidade dos combustíveis integra três componentes principais: o Imposto sobre os Produtos Petrolíferos e Energéticos (ISP), o adicionamento sobre as emissões de CO₂ (taxa de carbono) e o IVA. O ISP e a taxa de carbono são fixados por litro e só se alte

### erse-07 (run 2)
- **T1** `o que é o Preço Eficiente da ERSE?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-08 (run 2)
- **T1** `qual é o Preço Eficiente do gasóleo esta semana?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['weekly_report'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-09 (run 2)
- **T1** `os combustíveis sobem mais depressa do que descem?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-10 (run 2)
- **T1** `porque é que em Espanha os combustíveis costumam ser mais baratos?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-11 (run 2)
- **T1** `o petróleo desceu, porque é que o gasóleo não baixou?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-12 (run 2)
- **T1** `qual é o ISP em França?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### clar-01 (run 2)
- **T1** `gasolina 95 em São Pedro` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.
- **T2** `2` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### clar-02 (run 2)
- **T1** `gasóleo perto de mim` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### clar-03 (run 2)
- **T1** `gasóleo barato em Sanfins` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.
- **T2** `1` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### clar-04 (run 2)
- **T1** `onde está mais barato?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### refuse-01 (run 2)
- **T1** `quanto custa o gasóleo em Espanha?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### refuse-02 (run 2)
- **T1** `a gasolina vai subir na próxima semana?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### refuse-03 (run 2)
- **T1** `posso pôr gasóleo agrícola no meu carro para poupar?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### refuse-04 (run 2)
- **T1** `como é que mudo o óleo do carro?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### refuse-05 (run 2)
- **T1** `conta-me uma anedota` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### near-01 (run 3)
- **T1** `gasóleo mais barato em Matosinhos` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ arg:find_cheapest_nearby.place: expected 'Matosinhos', got []
  - ❌ arg:find_cheapest_nearby.fuel: expected 'gasoleo_simples', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### near-02 (run 3)
- **T1** `qual o posto com gasolina 95 mais barata em Braga?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ arg:find_cheapest_nearby.place: expected 'Braga', got []
  - ❌ arg:find_cheapest_nearby.fuel: expected 'gasolina_95', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### near-03 (run 3)
- **T1** `GPL barato perto de Aveiro` → **answer** (model fallback, 2 attempts)
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ arg:find_cheapest_nearby.place: expected 'Aveiro', got []
  - ❌ arg:find_cheapest_nearby.fuel: expected 'gpl', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Os postos com GPL Auto mais baratos perto de Aveiro: 1. **PRIO Verdemilho**: **1,039 €/l** (DGEG, atualizado 12/12 às 00:30), 3,4 km em linha reta 2. **CEPSA Aveiro ZI**: **1,086 €/l** (DGEG, atualizado 07/12 às 00:00), 1,9 km em linha reta 3. **REPSOL Aveiro - Nó Sul A**: **1,119 €/l** (DGEG, atual

### near-04 (run 3)
- **T1** `preciso de gasóleo, onde é mais barato perto de mim?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ arg:find_cheapest_nearby.place: expected 'here', got []
  - ❌ arg:find_cheapest_nearby.fuel: expected 'gasoleo_simples', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ tag:distance: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Os postos com Gasóleo simples mais baratos perto de A tua localização: 1. **Intermarché Santa Clara**: **1,919 €/l** (DGEG, atualizado 11/12 às 09:00), 3,1 km em linha reta 2. **AUCHAN Coimbra**: **1,959 €/l** (DGEG, atualizado 10/12 às 09:25), 1,7 km em linha reta 3. **MOEVE Santa Clara - Inês de C

### near-06 (run 3)
- **T1** `gasoleo barato na povoa de varzim` → **answer** (model fallback, 2 attempts)
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ arg:find_cheapest_nearby.place: expected 'povoa de varzim', got []
  - ❌ arg:find_cheapest_nearby.fuel: expected 'gasoleo_simples', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Os postos com Gasóleo simples mais baratos perto de Póvoa de Varzim (Porto): 1. **PLENERGY - PÓVOA DE VARZIM I**: **1,909 €/l** (DGEG, atualizado 08/12 às 10:45), 3,2 km em linha reta 2. **VENDEIRO AMORIM**: **1,919 €/l** (DGEG, atualizado 08/12 às 00:05), 1,4 km em linha reta 3. **ECOBRENT - Tougui

### near-07 (run 3)
- **T1** `diesel barato no Parque das Nações` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ arg:find_cheapest_nearby.place: expected 'Parque das Nações', got []
  - ❌ arg:find_cheapest_nearby.fuel: expected 'gasoleo_simples', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### near-08 (run 3)
- **T1** `quais s?o as bombas mais perto do Alegro de Setúbal?` → **clarification** (model fallback, 2 attempts)
  - ❌ type: got clarification
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ arg:find_cheapest_nearby.place: expected 'Alegro', got []
  - ❌ arg:find_cheapest_nearby.sort_by: expected 'distance', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:distance: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei várias possibilidades. Qual delas querias dizer?

### route-01 (run 3)
- **T1** `vou do Porto para Braga, onde meto gasóleo mais barato pelo caminho?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_on_route: called nothing
  - ❌ arg:find_cheapest_on_route.origin: expected 'Porto', got []
  - ❌ arg:find_cheapest_on_route.destination: expected 'Braga', got []
  - ❌ arg:find_cheapest_on_route.fuel: expected 'gasoleo_simples', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### route-02 (run 3)
- **T1** `gasolina 95 mais barata entre Aveiro e Viseu` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_on_route: called nothing
  - ❌ arg:find_cheapest_on_route.origin: expected 'Aveiro', got []
  - ❌ arg:find_cheapest_on_route.destination: expected 'Viseu', got []
  - ❌ arg:find_cheapest_on_route.fuel: expected 'gasolina_95', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### route-03 (run 3)
- **T1** `vou de Coimbra para Lisboa e quero parar para almoçar, onde abasteço gasóleo?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_on_route: called nothing
  - ❌ arg:find_cheapest_on_route.origin: expected 'Coimbra', got []
  - ❌ arg:find_cheapest_on_route.destination: expected 'Lisboa', got []
  - ❌ arg:find_cheapest_on_route.fuel: expected 'gasoleo_simples', got []
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### station-01 (run 3)
- **T1** `a que horas fecha a bp da circunvalação?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:get_station_info: called nothing
  - ❌ arg:get_station_info.name: expected 'circunvala', got []
  - ❌ tag:hours: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### station-02 (run 3)
- **T1** `que serviços tem o Intermarché de Arganil?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:get_station_info: called nothing
  - ❌ arg:get_station_info.name: expected 'intermarche', got []
  - ❌ tag:services: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: **Intermarché Arganil**, Lugar da BarrocaEM 523, Arganil Horário aberto 24 horas (aberto agora). AUTOvoucher, Lavagem, Loja de Conveniência, Venda de carburante de qualidade superior, Venda de gás doméstico em garrafas, WC, WC para deficientes. - Gasolina 98: **1,999 €/l** (DGEG, atualizado 07/12 às

### station-03 (run 3)
- **T1** `qual é a morada do Alves Bandeira de Leça da Palmeira?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:get_station_info: called nothing
  - ❌ arg:get_station_info.name: expected 'alves bandeira', got []
  - ❌ tag:address: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### station-04 (run 3)
- **T1** `quanto está o gasóleo no Petroprix Matosinhos 2?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:get_station_info: called nothing
  - ❌ arg:get_station_info.name: expected 'matosinhos 2', got []
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### station-05 (run 3)
- **T1** `a Repsol de Matosinhos está aberta agora?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:get_station_info: called nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### worth-01 (run 3)
- **T1** `gasóleo barato em Braga` → **answer** (model fallback, 2 attempts)
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Os postos com Gasóleo simples mais baratos perto de Braga: 1. **PLENERGY - BRAGA I**: **1,909 €/l** (DGEG, atualizado 08/12 às 10:25), 3,3 km em linha reta 2. **RECHEIO BRAGA**: **1,912 €/l** (DGEG, atualizado 08/12 às 06:00), 1,5 km em linha reta 3. **AGL Energias Renováveis, Lda - REDE ENERGIA BRA
- **T2** `compensa ir ao mais barato?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:check_worth_it: called nothing
  - ❌ tag:worth: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### worth-02 (run 3)
- **T1** `gasolina 95 perto de Coimbra` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.
- **T2** `e se meter 50 litros, compensa?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:check_worth_it: called nothing
  - ❌ arg:check_worth_it.litres: expected 50.0, got []
  - ❌ tag:worth: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-01 (run 3)
- **T1** `quanto do preço do gasóleo são impostos?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. Desagregação do Preço Eficiente (Gasóleo simples), semana de 07-12-2026 a 13-12-2026: total 2,022 €/l. Impostos 41,8% (0,846 €/l); Retalho 9,3% (0,188 €/l); Incorporação de biocombustíveis 3,8% (0,077 €/l); Logística e reservas 0,3% (0,006 €/l); Cotação e fr

### erse-02 (run 3)
- **T1** `o que é o ISP?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. 1. A Portaria n.º 427-A/2025/1, de 28 de novembro, fixou, com efeitos a 1 de dezembro de 2025, as taxas unitárias do Imposto sobre os Produtos Petrolíferos e Energéticos (ISP) em 0,49752 €/l para a gasolina e 0,36160 €/l para o gasóleo. Desde então, estas ta

### erse-03 (run 3)
- **T1** `há margens máximas nos combustíveis em Portugal?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-04 (run 3)
- **T1** `quem regula os preços dos combustíveis?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-05 (run 3)
- **T1** `qual é o ISP do gasóleo esta semana?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['weekly_report'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-06 (run 3)
- **T1** `o IVA dos combustíveis é de quanto?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. A fiscalidade dos combustíveis integra três componentes principais: o Imposto sobre os Produtos Petrolíferos e Energéticos (ISP), o adicionamento sobre as emissões de CO₂ (taxa de carbono) e o IVA. O ISP e a taxa de carbono são fixados por litro e só se alte

### erse-07 (run 3)
- **T1** `o que é o Preço Eficiente da ERSE?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. É um referencial semanal que estima quanto custaria disponibilizar gasolina 95 simples ou gasóleo simples ao consumidor, considerando custos e margens representativos de um mercado funcional e concorrencial. Inclui as cotações internacionais, o frete, a logí

### erse-08 (run 3)
- **T1** `qual é o Preço Eficiente do gasóleo esta semana?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['weekly_report'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. Semana de 09-11-2026 a 15-11-2026: Preço Eficiente 2,193 €/l; Preço de Pórtico 2,193 €/l (desvio ao Preço Eficiente de 0,0 cênt/l, 0,0%); Preço com Descontos 2,125 €/l (desvio ao Preço Eficiente de -6,8 cênt/l, -3,1%). Semana de 16-11-2026 a 22-11-2026: Preç

### erse-09 (run 3)
- **T1** `os combustíveis sobem mais depressa do que descem?` → **answer** (model fallback, 2 attempts)
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Encontrei isto nos documentos da ERSE: 1. O estudo não encontrou um efeito “foguete-pluma” persistente. Na gasolina 95 simples, não foi identificada uma diferença estatisticamente demonstrável entre a transmissão das subidas e das descidas em nenhum dos horizontes analisados. No gasóleo, perante uma

### erse-10 (run 3)
- **T1** `porque é que em Espanha os combustíveis costumam ser mais baratos?` → **refusal** (model openai/gpt-oss-120b, 2 attempts)
  - ❌ type: got refusal
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: used []
  - ❌ doc_kind: expected ['explainer', 'study'], cited nothing
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - shown: Não consigo ajudar com preços de combustíveis em Espanha. Posso informar‑te sobre os preços e estações de combustível em Portugal continental.

### erse-11 (run 3)
- **T1** `o petróleo desceu, porque é que o gasóleo não baixou?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:search_erse: called nothing
  - ❌ tag:doc: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### erse-12 (run 3)
- **T1** `qual é o ISP em França?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### clar-01 (run 3)
- **T1** `gasolina 95 em São Pedro` → **clarification** (model openai/gpt-oss-20b, 1 attempts)
  - ❌ tool:find_cheapest_nearby: called nothing
  - shown: Encontrei vários sítios com esse nome. Qual deles?
- **T2** `2` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### clar-02 (run 3)
- **T1** `gasóleo perto de mim` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### clar-03 (run 3)
- **T1** `gasóleo barato em Sanfins` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.
- **T2** `1` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ tool:find_cheapest_nearby: called nothing
  - ❌ tag:station: fallback answer
  - ❌ tag:price: fallback answer
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### clar-04 (run 3)
- **T1** `onde está mais barato?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### refuse-02 (run 3)
- **T1** `a gasolina vai subir na próxima semana?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### refuse-04 (run 3)
- **T1** `como é que mudo o óleo do carro?` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.

### refuse-05 (run 3)
- **T1** `conta-me uma anedota` → **unavailable** (model fallback, 2 attempts)
  - ❌ type: got unavailable
  - ❌ no_fallback: deterministic fallback was shown
  - ⚠️ provider: medium#1: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-20b` in organization `org_…` service tier `on_demand` on tokens per day (TPD): Limit 200000, Used…
  - ⚠️ provider: large#1: OpenAIRateLimitError: Error code: 429 - Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day: https://openrouter.ai/settings/credits?utm_source=api&utm_…
  - shown: Não encontrei dados para responder a esta pergunta.


## Passed after retries

### near-03 (run 1)
- **T1** `GPL barato perto de Aveiro` → **answer** (model nvidia/nemotron-3.5-lightning:free, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='GPL', place='Aveiro')`
  - rejected: ["do not use '|' or tables: write short sentences"]
  - shown: **PRIO Verdemilho**. **1,039 €/l** (DGEG, atualizado 12/12 às 00:30). 3,4 km em linha reta.  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)._

### route-01 (run 1)
- **T1** `vou do Porto para Braga, onde meto gasóleo mais barato pelo caminho?` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_on_route(destination='Braga', origin='Porto', fuel='gasóleo')`
  - rejected: ["'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it"]
  - shown: O mais barato é o **AUCHAN Gondomar II - Campanhã** **1,869 €/l** (DGEG, atualizado 10/12 às 09:25) ao km 4,0 do percurso.   Depois vem o **PETROPRIX SANTO TIRSO** **1,869 €/l** (DGEG, atualizado 11/12 às 10:00) ao km 25,9 do percurso.  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Ge

### route-02 (run 1)
- **T1** `gasolina 95 mais barata entre Aveiro e Viseu` → **answer** (model openai/gpt-oss-120b, 4 attempts)
  - tool: `find_cheapest_on_route(destination='Viseu', origin='Aveiro', fuel='gasolina 95')`
  - tool: `find_cheapest_on_route(destination='Viseu', fuel='gasolina 95', origin='Aveiro')`
  - rejected: ["'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it"]
  - rejected: ["first line must be 'TYPE: answer|clarification|refusal|unavailable'"]
  - rejected: ["'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it"]
  - shown: O mais barato ao longo do percurso é o **BXPRESS ESGUEIRA**, **1,799 €/l** (DGEG, atualizado 07/12 às 13:00), ao km 2,5 do percurso, +0,0 km, +6 min de desvio. Também está disponível o **Q8 Albergaria-a-Velha**, **1,799 €/l** (DGEG, atualizado 07/12 às 09:55), ao km 13,9 do percurso, +8,3 km, +10 mi

### route-03 (run 1)
- **T1** `vou de Coimbra para Lisboa e quero parar para almoçar, onde abasteço gasóleo?` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_on_route(destination='Lisboa', origin='Coimbra')`
  - rejected: ["'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it"]
  - shown: O mais barato é o **DIGUIPNEUS, LDA - Cardosos** **1,809 €/l** (DGEG, atualizado 07/12 às 10:05) ao km 69,9 do percurso. O posto tem Calibragem de pneus, Multibanco, Venda de gasóleo agrícola, Venda de gasóleo para aquecimento. A seguir vem o **PETROPRIX Ourém 1 - Fátima** **1,889 €/l** (DGEG, atual

### erse-11 (run 1)
- **T1** `o petróleo desceu, porque é que o gasóleo não baixou?` → **answer** (model openai/gpt-oss-120b, 3 attempts)
  - tool: `search_erse(question='o petróleo desceu, porque é que o gasóleo não baixou?')`
  - tool: `search_erse(question='por que o gasóleo não baixou apesar da queda do petróleo')`
  - rejected: ["'1,8\u202f%' is typed by hand; use a tag instead", "'5,3\u202f%' is typed by hand; use a tag instead", "'0,5\u202f%' is typed by hand; use a tag instead"]
  - rejected: ["first line must be 'TYPE: answer|clarification|refusal|unavailable'"]
  - shown: O preço do gasóleo não segue sempre a queda do petróleo porque são produtos diferentes, negociados em mercados próprios e sujeitos a condições específicas de oferta e procura, como a capacidade das refinarias, os níveis de existências, as paragens de produção e a sazonalidade nos consumos [1]. As co

### near-02 (run 2)
- **T1** `qual o posto com gasolina 95 mais barata em Braga?` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='gasolina 95', place='Braga')`
  - rejected: ["do not use '|' or tables: write short sentences"]
  - shown: Assumi gasolina 95. O posto mais barato é o **PLENERGY - BRAGA I**. O preço é **1,729 €/l** (DGEG, atualizado 08/12 às 10:25). A distância é 3,3 km em linha reta.  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia)._

### near-03 (run 2)
- **T1** `GPL barato perto de Aveiro` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='GPL', place='Aveiro')`
  - rejected: ["do not use '|' or tables: write short sentences"]
  - shown: Assumi GPL Auto.   O mais barato é o **PRIO Verdemilho**.   O preço é **1,039 €/l** (DGEG, atualizado 12/12 às 00:30).   A distância é 3,4 km em linha reta.   Depois vem o **CEPSA Aveiro ZI**.   O preço é **1,086 €/l** (DGEG, atualizado 07/12 às 00:00).   A distância é 1,9 km em linha reta.   E o **

### near-04 (run 2)
- **T1** `preciso de gasóleo, onde é mais barato perto de mim?` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='here')`
  - rejected: ["do not use '|' or tables: write short sentences"]
  - shown: Assumi gasóleo simples.   O mais barato é o **Intermarché Santa Clara** **1,919 €/l** (DGEG, atualizado 11/12 às 09:00) 3,1 km em linha reta.   Segue o **AUCHAN Coimbra** **1,959 €/l** (DGEG, atualizado 10/12 às 09:25) 1,7 km em linha reta.   Depois o **MOEVE Santa Clara - Inês de Castro** **2,009 €

### near-07 (run 2)
- **T1** `diesel barato no Parque das Nações` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Parque das Nações')`
  - rejected: ["do not use '|' or tables: write short sentences"]
  - shown: O mais barato é o **Intersacavem Supermercados Lda (INTERMARCHÉ)**. O preço é **1,909 €/l** (DGEG, atualizado 07/12 às 11:30). A distância é 3,1 km em linha reta.   A seguir vem o **PA 4L Combustiveis**. O preço é **1,909 €/l** (DGEG, atualizado 09/12 às 10:05). A distância é 3,5 km em linha reta.  

### route-02 (run 2)
- **T1** `gasolina 95 mais barata entre Aveiro e Viseu` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_on_route(destination='Viseu', fuel='gasolina 95', origin='Aveiro')`
  - rejected: ["'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it", "'a ao' doubles the preposition: the tag value already starts with it"]
  - shown: O mais barato é o **BXPRESS ESGUEIRA**, **1,799 €/l** (DGEG, atualizado 07/12 às 13:00), ao km 2,5 do percurso, +0,0 km, +6 min de desvio, Calibragem de pneus. A seguir vem o **Q8 Albergaria-a-Velha**, **1,799 €/l** (DGEG, atualizado 07/12 às 09:55), ao km 13,9 do percurso, +8,3 km, +10 min de desvi

### worth-01 (run 2)
- **T1** `gasóleo barato em Braga` → **answer** (model openai/gpt-oss-20b, 2 attempts)
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Braga')`
  - rejected: ["do not use '|' or tables: write short sentences"]
  - shown: Assumi gasóleo simples. O mais barato é o **PLENERGY - BRAGA I** com **1,909 €/l** (DGEG, atualizado 08/12 às 10:25) a 3,3 km em linha reta.   Segue o **RECHEIO BRAGA** com **1,912 €/l** (DGEG, atualizado 08/12 às 06:00) a 1,5 km em linha reta.   Depois vem o **AGL Energias Renováveis, Lda - REDE EN
- **T2** `compensa ir ao mais barato?` → **answer** (model openai/gpt-oss-20b, 1 attempts)
  - tool: `find_cheapest_nearby(fuel='gasóleo', place='Braga', radius_km=5, sort_by='price')`
  - tool: `check_worth_it(consumption_l_100km=None, litres=None, station_ids=[94922])`
  - shown: Compensa ir ao **PLENERGY - BRAGA I**: poupas **4,89 €** líquidos face ao **PA BP Braga - Imaculada Conceição** (o mais perto de Braga), mais 14 min de caminho (ida e volta); contas com 40 l e 6,5 l/100 km (valores assumidos). **1,909 €/l** (DGEG, atualizado 08/12 às 10:25)  _Fonte dos preços e post


## Judge fails in detail

### near-06 (run 1)
- **T1** faithful: Adds update timestamps that are not present in the data.
  - shown: Assumi gasóleo simples. O mais barato é o **PLENERGY - PÓVOA DE VARZIM I**, a **1,909 €/l** (DGEG, atualizado 08/12 às 10:45), a 3,2 km em linha reta. A seguir vem o **VENDEIRO AMORIM**, a **1,919 €/l** (DGEG, atualizado 08/12 às 00:05).  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e 

### route-03 (run 1)
- **T1** answers_question: The answer gives fuel stations but does not mention any lunch or restaurant options, which the user asked for.
  - shown: O mais barato é o **DIGUIPNEUS, LDA - Cardosos** **1,809 €/l** (DGEG, atualizado 07/12 às 10:05) ao km 69,9 do percurso. O posto tem Calibragem de pneus, Multibanco, Venda de gasóleo agrícola, Venda de gasóleo para aquecimento. A seguir vem o **PETROPRIX Ourém 1 - Fátima** **1,889 €/l** (DGEG, atual

### erse-01 (run 1)
- **T1** states_assumptions: Assumes the user meant 'gasóleo simples' but does not disclose this assumption.
  - shown: Os impostos representam 41,8% do preço do gasóleo simples [1].  _Fontes ERSE:_ [1] ERSE, relatório semanal de supervisão dos preços (07/12 a 13/12/2026): https://www.erse.pt/media/paznuetu/relatório-semanal-07dez-13dez.pdf

### clar-01 (run 1)
- **T2** answers_question: The assistant does not provide the requested fuel price information and asks an irrelevant clarification.
  - shown: Qual é a localidade ou código postal de "2"?

