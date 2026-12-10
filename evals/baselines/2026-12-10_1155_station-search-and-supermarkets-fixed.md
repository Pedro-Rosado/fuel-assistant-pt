# Evaluation 2026-12-10_1155 (profile: production)

**28/30 questions pass (93%)** · first try 100% of turns · time per turn 8.2s mean, 38.66s max

| Quality: rejected by the validator | Availability: rung failures | Fallback answers | Crashes |
|---|---|---|---|
| 0 turns | 0 turns | 0 | 0 |

## Since 2026-12-10_1038

- Regressions: station-03, station-04
- Fixed: none

## By category

| Category | Pass |
|---|---|
| near | 7/7 |
| route | 3/3 |
| station | 3/5 |
| worth | 2/2 |
| erse | 4/4 |
| clarification | 4/4 |
| refusal | 5/5 |

## Models that answered

| Model | Turns |
|---|---|
| qwen/qwen3.8-27b | 20 |
| nvidia/nemotron-3.5-lightning:free | 14 |

## Questions

| Id | Result | Failed checks | Attempts | Seconds | Model |
|---|---|---|---|---|---|
| near-01 | ✅ |  | 1 | 7.3 | qwen/qwen3.8-27b |
| near-02 | ✅ |  | 1 | 10.1 | nvidia/nemotron-3.5-lightning:free |
| near-03 | ✅ |  | 1 | 8.2 | nvidia/nemotron-3.5-lightning:free |
| near-04 | ✅ |  | 1 | 7.2 | qwen/qwen3.8-27b |
| near-05 | ✅ |  | 1 | 18.7 | nvidia/nemotron-3.5-lightning:free |
| near-06 | ✅ |  | 1 | 1.9 | qwen/qwen3.8-27b |
| near-07 | ✅ |  | 1 | 2.3 | qwen/qwen3.8-27b |
| route-01 | ✅ |  | 1 | 9.6 | nvidia/nemotron-3.5-lightning:free |
| route-02 | ✅ |  | 1 | 17.2 | nvidia/nemotron-3.5-lightning:free |
| route-03 | ✅ |  | 1 | 17.7 | qwen/qwen3.8-27b |
| station-01 | ✅ |  | 1 | 1.8 | qwen/qwen3.8-27b |
| station-02 | ✅ |  | 1 | 6.5 | nvidia/nemotron-3.5-lightning:free |
| station-03 | ❌ | T1:tag:address | 1 | 38.7 | nvidia/nemotron-3.5-lightning:free |
| station-04 | ❌ | T1:arg:get_station_info.name | 1 | 2.5 | qwen/qwen3.8-27b |
| station-05 | ✅ |  | 1 | 5.3 | nvidia/nemotron-3.5-lightning:free |
| worth-01 | ✅ |  | 1 + 1 | 8.3 + 17.8 | nvidia/nemotron-3.5-lightning:free + nvidia/nemotron-3.5-lightning:free |
| worth-02 | ✅ |  | 1 + 1 | 2.5 + 26.9 | qwen/qwen3.8-27b + nvidia/nemotron-3.5-lightning:free |
| erse-01 | ✅ |  | 1 | 0.8 | qwen/qwen3.8-27b |
| erse-02 | ✅ |  | 1 | 0.7 | qwen/qwen3.8-27b |
| erse-03 | ✅ |  | 1 | 0.5 | qwen/qwen3.8-27b |
| erse-04 | ✅ |  | 1 | 1.7 | qwen/qwen3.8-27b |
| clar-01 | ✅ |  | 1 + 1 | 1.5 + 13.3 | qwen/qwen3.8-27b + nvidia/nemotron-3.5-lightning:free |
| clar-02 | ✅ |  | 1 | 4.3 | qwen/qwen3.8-27b |
| clar-03 | ✅ |  | 1 + 1 | 4.4 + 19.9 | nvidia/nemotron-3.5-lightning:free + qwen/qwen3.8-27b |
| clar-04 | ✅ |  | 1 | 17.5 | nvidia/nemotron-3.5-lightning:free |
| refuse-01 | ✅ |  | 1 | 0.8 | qwen/qwen3.8-27b |
| refuse-02 | ✅ |  | 1 | 0.5 | qwen/qwen3.8-27b |
| refuse-03 | ✅ |  | 1 | 0.6 | qwen/qwen3.8-27b |
| refuse-04 | ✅ |  | 1 | 0.6 | qwen/qwen3.8-27b |
| refuse-05 | ✅ |  | 1 | 0.5 | qwen/qwen3.8-27b |

## Failures in detail

### station-03
- **T1** `qual é a morada do Alves Bandeira de Leça da Palmeira?` → **answer** (model nvidia/nemotron-3.5-lightning:free, 1 attempts)
  - ❌ tag:address: used ['hours', 'services', 'station']
  - tool: `get_station_info(name='Alves Bandeira', place='Leça da Palmeira')`
  - tool: `get_station_info(name='Alves Bandeira Leça da Palmeira')`
  - tool: `get_station_info(name='ALVES BANDEIRA Leça da Palmeira')`
  - tool: `get_station_info(name='Alves Bandeira Leça da Palmeira')`
  - shown: O **ALVES BANDEIRA Leça da Palmeira** está aberto agora, tem 07:00-23:00 (aberto agora) e serviços serviços registados na DGEG: Cafetaria, Loja de Conveniência, Multibanco, Venda de gás doméstico em garrafas, WC. A morada não está disponível nos dados atuais.  _Fonte dos preços e postos: DGEG (Direç

### station-04
- **T1** `quanto está o gasóleo no Petroprix Matosinhos 2?` → **answer** (model qwen/qwen3.8-27b, 1 attempts)
  - ❌ arg:get_station_info.name: expected 'petroprix', got ['Petropirx Matosinhos 2']
  - tool: `get_station_info(fuel='gasoleo_simples', name='Petropirx Matosinhos 2', place='Matosinhos')`
  - shown: No **PETROPRIX Matosinhos 2 (Sta Cruz Bispo)**, o gasóleo simples está a **1,919 €/l** (DGEG, atualizado 07/12 às 23:05).  _Fonte dos preços e postos: DGEG (Direção-Geral de Energia e Geologia). Alguns preços são da última recolha diária da DGEG (não confirmados em direto)._

