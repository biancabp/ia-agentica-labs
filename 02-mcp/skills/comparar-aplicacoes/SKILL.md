---
name: comparar-aplicacoes
description: Compara duas aplicações de renda fixa (CDB, LCI, LCA, Tesouro Direto ou poupança) para o mesmo valor e prazo e diz qual rende mais no líquido. Use quando o usuário pedir para comparar duas opções, escolher entre dois investimentos ou perguntar qual rende mais, como "CDB de 110% do CDI ou LCI de 92%?". Não use para calcular uma aplicação só.
---

Siga os passos na ordem.

1. Anote, para cada uma das duas opções, o produto (cdb, lci, lca, tesouro ou poupanca), a taxa (em % ao ano ou em % do CDI), o valor aplicado e o prazo. O valor e o prazo são os mesmos para as duas. Se faltar algum desses dados, pergunte ao usuário antes de calcular.
2. Se alguma taxa vier em % do CDI, chame `nosso_get_indicator` com name "cdi" e calcule a taxa anual multiplicando o CDI pelo percentual (por exemplo, 110% de um CDI de 14,90% ao ano dá 16,39% ao ano). Se a consulta falhar, diga que não conseguiu o CDI e peça o valor ao usuário; nunca invente o CDI.
3. Converta o prazo para dias corridos (um mês vale 30 dias).
4. Chame `nosso_net_yield` uma vez para cada opção, com o valor, a taxa anual em % ao ano, os dias e o produto. Se a ferramenta devolver erro de argumento, corrija o argumento e tente de novo uma única vez.
5. Chame `nosso_search_finance_docs` uma vez com a consulta "garantia do FGC para <produto 1> e <produto 2>" para dizer se cada produto tem cobertura do FGC. Se a busca não trouxer a informação, escreva "não consta nas fichas" na coluna do FGC.
6. Chame `time_get_current_time` com timezone "America/Sao_Paulo" para registrar a data da consulta.

Responda neste formato exato, sem texto antes da tabela:

| Opção | Taxa anual usada | Rendimento líquido | Valor final | FGC |
|---|---|---|---|---|
| <produto e taxa> | <x,xx% a.a.> | R$ <valor> | R$ <valor> | <sim ou não> |
| <produto e taxa> | <x,xx% a.a.> | R$ <valor> | R$ <valor> | <sim ou não> |

Depois da tabela, escreva uma frase dizendo qual opção rende mais no líquido e por quanto, e outra com o CDI usado e a data da consulta (omita a segunda se nenhuma taxa estava em % do CDI). Se a diferença for menor que 1% do valor aplicado, diga que é praticamente um empate e que a liquidez e o prazo devem decidir.
