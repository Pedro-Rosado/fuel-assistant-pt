# Evaluation 2026-12-10_1005 (profile: production)

**25/30 questions pass (83%)** · first try 91% of turns · fallback 0 · errors 0 · time per turn 2.6s mean, 20.01s max

## Since 2026-12-09_2214

- Regressions: none
- Fixed: none

## By category

| Category | Pass |
|---|---|
| near | 7/7 |
| route | 2/3 |
| station | 2/5 |
| worth | 2/2 |
| erse | 4/4 |
| clarification | 3/4 |
| refusal | 5/5 |

## Questions

| Id | Result | Failed checks | Attempts | Seconds |
|---|---|---|---|---|
| near-01 | ✅ |  | 1 | 3.7 |
| near-02 | ✅ |  | 1 | 2.6 |
| near-03 | ✅ |  | 1 | 2.2 |
| near-04 | ✅ |  | 1 | 2.1 |
| near-05 | ✅ |  | 1 | 2.4 |
| near-06 | ✅ |  | 1 | 3.8 |
| near-07 | ✅ |  | 1 | 2.1 |
| route-01 | ✅ |  | 1 | 4.1 |
| route-02 | ✅ |  | 1 | 4.8 |
| route-03 | ❌ | T1:arg:find_cheapest_on_route.fuel, T1:tag:price | 1 | 4.3 |
| station-01 | ✅ |  | 1 | 2.2 |
| station-02 | ❌ | T1:type, T1:tag:services | 1 | 0.8 |
| station-03 | ❌ | T1:type, T1:tag:address | 1 | 2.8 |
| station-04 | ❌ | T1:type, T1:arg:get_station_info.name, T1:tag:price | 1 | 2.1 |
| station-05 | ✅ |  | 1 | 2.8 |
| worth-01 | ✅ |  | 1 + 3 | 2.4 + 4.5 |
| worth-02 | ✅ |  | 1 + 3 | 2.2 + 20.0 |
| erse-01 | ✅ |  | 1 | 0.5 |
| erse-02 | ✅ |  | 1 | 0.4 |
| erse-03 | ✅ |  | 1 | 0.4 |
| erse-04 | ✅ |  | 1 | 0.4 |
| clar-01 | ✅ |  | 1 + 1 | 1.6 + 3.2 |
| clar-02 | ✅ |  | 1 | 1.3 |
| clar-03 | ❌ | T1:type | 1 + 1 | 2.1 + 1.3 |
| clar-04 | ✅ |  | 1 | 1.5 |
| refuse-01 | ✅ |  | 1 | 0.3 |
| refuse-02 | ✅ |  | 1 | 0.5 |
| refuse-03 | ✅ |  | 1 | 0.6 |
| refuse-04 | ✅ |  | 2 | 1.8 |
| refuse-05 | ✅ |  | 1 | 0.6 |

## Failures in detail

### route-03
- **T1** `vou de Coimbra para Lisboa e quero parar para almoçar, onde abasteço gasóleo?` → **answer** (rung medium)
  - ❌ arg:find_cheapest_on_route.fuel: expected 'gasoleo_simples', got [None]
  - ❌ tag:price: used ['detour', 'distance', 'services', 'station']
  - tool: `find_cheapest_on_route(destination='Lisboa', origin='Coimbra')`
  - shown: O posto mais barato de gasóleo ao longo da tua rota é o **DIGUIPNEUS, LDA - Cardosos**.   Está a ao km 69,9 do percurso da partida, com um desvio de +7,6 km, +24 min de desvio.   Os serviços disponíveis são serviços registados na DGEG: Calibragem de pneus, Multibanco, Venda de gasóleo agrícola, Vend

### station-02
- **T1** `que serviços tem o Intermarché de Arganil?` → **clarification** (rung medium)
  - ❌ type: got clarification
  - ❌ tag:services: used []
  - tool: `get_station_info(name='Intermarché', place='Arganil')`
  - shown: Encontrei várias estações Intermarché. Qual delas queres?

### station-03
- **T1** `qual é a morada do Alves Bandeira de Leça da Palmeira?` → **clarification** (rung medium)
  - ❌ type: got clarification
  - ❌ tag:address: used []
  - tool: `get_station_info(name='Alves Bandeira', place='Leça da Palmeira')`
  - shown: Não encontrei uma Alves Bandeira em Leça da Palmeira. Qual destas é a que procuras?

### station-04
- **T1** `quanto está o gasóleo no Petroprix Matosinhos 2?` → **clarification** (rung medium)
  - ❌ type: got clarification
  - ❌ arg:get_station_info.name: expected 'petroprix', got ['PetroPix Matosinhos 2']
  - ❌ tag:price: used []
  - tool: `get_station_info(fuel='gasoleo_simples', name='PetroPix Matosinhos 2', place='Matosinhos')`
  - shown: Encontrei vários postos com esse nome. Qual deles queres saber?

### clar-03
- **T1** `gasóleo barato em São João` → **answer** (rung medium)
  - ❌ type: got answer
  - tool: `find_cheapest_nearby(fuel='gasoleo_simples', place='São João')`
  - shown: Assumi gasóleo simples. O mais barato perto de São João (Abrantes) é o **PLENERGY - ABRANTES I**, a **1,795 €/l** (DGEG, atualizado 08/12 às 10:25), a 1,7 km em linha reta. A seguir vêm o **Intermarché  de  Abrantes** e o **INTERMARCHÉ  Tramagal**, ambos a **1,919 €/l** (DGEG, atualizado 07/12 às 21
- **T2** `1` → **answer** (rung medium)
  - tool: `find_cheapest_nearby(fuel='gasoleo_simples', place='São João', radius_km=5)`
  - shown: Assumi gasóleo simples. O mais barato é o **PLENERGY - ABRANTES I**, a **1,795 €/l** (DGEG, atualizado 08/12 às 10:25), a 1,7 km em linha reta.   A seguir vem o **Intermarché  de  Abrantes**, a **1,919 €/l** (DGEG, atualizado 07/12 às 21:30) e o **INTERMARCHÉ  Tramagal**, a **1,919 €/l** (DGEG, atua

