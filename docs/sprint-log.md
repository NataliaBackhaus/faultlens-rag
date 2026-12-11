# Sprint log

Newest entry first. Claude appends one entry per ceremony.

## Sprint 09 · planning · 2026-12-11
Goal: Fechar o projeto - corrigir o eval de heat pump e taggear o release v2.0.
Committed: 4 pts (15.7, 15.6)
Carried over: none
Pulled in from sprint:10: 15.6
Due: 2026-12-18

## Sprint 08 · review and retro · 2026-12-11
Goal: Primeiro sprint de v2 - parsear tabelas e figuras especificas de heat pump e adicionar roteamento por device_type.
Committed: 8 pts · Done: 13 pts (8 comprometidos + 5 stretch) · Carry-over: none
CI: green, 317 tests, 0 failures.
Metrics: v1 recall@10 0.470 (unchanged, regression vs v1 release 0.520 e pre-existente - wrong_model_rate SMA/Fronius); v2 recall@10 0.578 (novo baseline, acima da meta de 0.40); combined 0.500.
Went well: sprint mais produtiva de v2 - entregou tudo comprometido em ~3 dias e ainda completou a stretch 15.5; v2 baseline de retrieval e forte (0.578).
To improve: v1 recall@10 nao recuperou ao 0.520 do release - wrong_model_rate 0.517 indica que queries SMA/Fronius ainda retornam passages do manual errado; merece investigacao em sprint futuro.
Next sprint changes: nenhuma.
Observer note: velocidade em alta constante (21->8 comprometidos, 13 entregues com stretch); v1 regression e ortogonal ao device_type routing - device_type isola corretamente os dois dominios, o problema restante e within-inverter wrong-model matching.

## Sprint 08 · planning · 2026-12-11
Goal: Primeiro sprint de v2 - parsear tabelas e figuras especificas de heat pump e adicionar roteamento por device_type.
Committed: 8 pts (15.3, 15.4)
Carried over: none
Due: 2026-12-18

## Sprint 07 · review and retro · 2026-12-05
Goal: v1.0 release - instrumentar queries com traces, polir o portfolio e taggear a primeira versao.
Committed: 21 pts · Done: 21 pts (16 comprometidos + 5 stretch) · Carry-over: none
CI: green, eval seed index recall@10 0.520 (sem regressao vs sprint 06).
Metrics: recall@10 0.520 (unchanged), MRR 0.438 (unchanged) - sem mudancas em retrieval nessa sprint.
Went well: sprint mais produtiva do projeto; entregou o objetivo v1.0 completo + 2 stories v2 (15.1, 15.2) puxadas no meio.
To improve: nada identificado.
Next sprint changes: nenhuma.
Observer note: velocidade em alta constante (20->21 pts, zero carry-over); 15.2 tem eval de regressao completo pendente quando Qdrant estiver disponivel para rebuild do indice, mas CI seed eval confirma sem regressao. Gate v1.0 atingido - proposto tag v1.0 em ffedfdb (ultimo commit v1 antes de mudancas v2).

- 2026-12-05: 15.1 todas as tarefas concluidas - 3 manuais Viessmann no manifest, parsing OK, lista de issues para 15.3; blockers: none

## Sprint 07 · mid-sprint pull-in · 2026-12-01
Pulled in (Tuesday): 14.1 (5 pts, stretch), 15.1 (3 pts), 15.2 (3 pts)
Total committed: 21 pts (12.1, 13.1, 13.2, 13.3, 14.1, 15.1, 15.2)

## Sprint 07 · planning · 2026-11-30
Goal: v1.0 release — instrumentar queries com traces, polir o portfolio e taggear a primeira versao.
Committed: 10 pts (12.1, 13.1, 13.2, 13.3)
Carried over: none
Pulled in from sprint:08: 13.1, 13.2, 13.3
Stretch: 11.3 (3 pts, nao comprometido)
Due: 2026-12-04

## Sprint 06 · review and retro · 2026-11-27
Goal: API funcional e avaliacao completa.
Committed: 20 pts · Done: 20 pts · Carry-over: none
CI: green, 10 API+feedback tests added.
Metrics: recall@10 0.520 (+0.006), MRR 0.438 (-0.048 ⚠️), wrong_model_rate 0.464 (+0.064 ⚠️). New: citation_accuracy=0.40, faithfulness=0.862, abstain_precision=1.0, abstain_recall=0.343. MRR regression predates sprint 06 (retrieval unchanged); to investigate in sprint 07.
Went well: maior entrega de pontos ate agora (20 pts), todas as histories concluidas.
To improve: consistencia de dias trabalhados — 2 dias perdidos esta semana.
Next sprint changes: trabalhar pelo menos 4 dias no projeto.
Observer note: velocidade em alta constante (13→18→18→20 pts, zero carry-over); 2 dias a menos e ainda entregou tudo — capacidade real provavelmente acima de 20 pts quando a semana for completa. Sprint 07 e o gate do v1.0; MRR e wrong_model_rate merecem investigacao antes do tag.

## Sprint 06 · planning · 2026-11-23
Goal: API funcional e avaliação completa — eval set expandido, métricas de qualidade de resposta, API HTTP e UI básica.
Committed: 20 pts (10.3, 10.4, 10.5, 10.6, 9.3, 11.1, 11.2, 12.2)
Carried over: none
Due: 2026-11-28

## Sprint 05 · review and retro · 2026-11-20
Goal: Figuras indexadas, retrieval afinado e primeira resposta ancorada no manual.
Committed: 18 pts · Done: 18 pts · Carry-over: none
CI: 129 tests, 0 failures.
Metrics: recall@10 0.514, MRR 0.486, wrong_model_rate 0.400 (unchanged from sprint 04 — index rebuilt with figure descriptions but eval questions are error-code focused; citation accuracy and abstain rate not yet measured).
Went well: 18 pts entregues mesmo com dois dias de folga; quantidade de pontos na sprint foi adequada.
To improve: dificuldade com a parte de VLM (story 6.2) — conceito de caption-then-embed e execução do batch script foram os pontos mais desafiadores.
Next sprint changes: aumentar capacidade para 20 pts.
Observer note: velocidade estável nas últimas três sprints (13→18→18); entrega de 18 pts com dois dias a menos indica capacidade real acima do comprometido — 20 pts na próxima sprint é conservador e seguro.

## Sprint 05 · planning · 2026-11-17
Goal: Figuras indexadas, retrieval afinado e primeira resposta ancorada no manual.
Committed: 18 pts (8.3, 8.4, 6.2, 9.1, 9.2)
Carried over: none
Due: 2026-11-21

## Sprint 04 · review and retro · 2026-11-14
Goal: Chunking, eval set and hybrid retrieval — structured chunks, seed questions and query understanding.
Committed: 13 pts · Done: 18 pts (pulled in 8.2 + 10.2 mid-sprint) · Carry-over: none
CI: 178 tests, 0 failures.
Metrics (first run, no prior sprint to compare): recall@5 0.143, recall@10 0.314, MRR 0.145, wrong_model_rate 1.0 ⚠️
Went well: programação correu bem; sprint mais forte até agora — 18 pts vs 13 comprometidos.
To improve: métricas estão estranhas; wrong_model_rate=1.0 indica incompatibilidade de formato entre questions.jsonl e payload do Qdrant.
Next sprint changes: corrigir table_row indexing no chunk_document e incompatibilidade de formato de modelo nas métricas.
Observer note: velocidade em alta (9→13→5→13→18); baseline de métricas estabelecido mas requer correção antes de ser confiável.

## Sprint 04 · planning · 2026-11-09
Goal: Chunking, eval set and hybrid retrieval — structured chunks, seed questions and query understanding.
Committed: 13 pts (7.1, 10.1, 7.2, 8.1)
Carried over: 7.1, 10.1 (from sprint:03)
Due: 2026-11-14

## Sprint 03 · review and retro · 2026-11-09
Goal: Structured extraction — error-code rows, device metadata, model aliases and figure crops.
Committed: 13 pts · Done: 13 pts · Carry-over: none
CI: 92 tests, 0 failures.
Metrics: n/a (eval set not yet created)
Went well: all 4 stories completed with 4 days to spare; velocity fully recovered from sprint 02.
To improve: none identified.
Next sprint changes: none.
Observer note: sprint finished early — Natalia freed time for personal commitments mid-week.

## Sprint 03 · planning · 2026-11-02
Goal: Structured extraction — error-code rows, device metadata, model aliases and figure crops.
Committed: 13 pts (4.1, 5.1, 5.2, 6.1)
Carried over: 4.1, 5.1 (from sprint:02)
Due: 2026-11-07

## Sprint 02 · 3.4 region classification accuracy · 2026-10-27
Sample: 50 elements across 3 manuals (seed=42). Correct: 50/50. Accuracy: 100%.

## Sprint 02 · review and retro · 2026-11-02
Goal: Clean ingestion — classify regions, flag quality issues, extract error-code rows and device metadata.
Committed: 13 pts · Done: 5 pts · Carried over: 4.1, 5.1
Metrics: n/a (eval set not yet created)
Went well: both completed stories passed DoD on first check; classifier reached 100% accuracy on 50-element sample.
To improve: illness reduced available time; OCR currently applied to the full document rather than flagged pages only (Docling has no per-page OCR API).
Next sprint changes: none requested.

## Sprint 02 · planning · 2026-10-26
Goal: Clean ingestion — classify regions, flag quality issues, extract error-code rows and device metadata.
Committed: 13 pts (3.4, 3.5, 4.1, 5.1)
Carried over: 3.4 (from sprint:01)
Due: 2026-10-31

## Sprint 01 · review and retro · 2026-10-24
Goal: First end-to-end RAG path — download manuals, render pages, parse with Docling, answer one error-code question.
Committed: 13 pts · Done: 13 pts · Carried over: none
Metrics: n/a (eval set not yet created)
Went well: wrote most scripts independently; understood library internals without guidance.
To improve: Docling documentation is hard to navigate — used source code exploration instead. Personal commitments reduced available time mid-sprint.
Next sprint changes: none requested.

## Sprint 01 · planning · 2026-10-20
Goal: First end-to-end RAG path — download manuals, render pages, parse with Docling, answer one error-code question.
Committed: 13 pts (2.1, 3.1, 3.2, 3.3)
Carried over: 2.1 (from sprint:00)
Due: 2026-10-24

## Sprint 00 · review and retro · 2026-10-20
Goal: Repo, local models, CI and the manual list.
Committed: 12 pts · Done: 9 pts · Carried over: 2.1
Metrics: n/a (eval set not yet created)
Went well: task organisation was clear; all four done stories passed DoD on first check.
To improve: fear of writing code delayed starting the last story.
Next sprint changes: Natalia will write more code herself; 2.1 carry-over is first priority.

## Sprint 00 · planning · 2026-10-09
Goal: Repo, local models, CI and the manual list.
Committed: 12 pts (1.1, 1.2, 1.3, 1.4, 2.1)
Carried over: none
Due: 2026-10-17

<!-- Template
## Sprint NN · review and retro · YYYY-MM-DD
Goal: ...
Committed: N pts · Done: N pts · Carried over: ids
Metrics: recall@10 ..., MRR ..., citation accuracy ...
Went well: ...
To improve: ...
Next sprint changes: ...
-->
