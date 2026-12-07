```sql rodape_dados_ate
select ['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'][month(max(mes))]
       || '/' || year(max(mes)) as ate
from ons.curtailment
where mes_completo
```

---

<div class="text-sm text-base-content-muted space-y-2">

**Fonte:** [ONS — Dados Abertos](https://dados.ons.org.br). Conjuntos: geração por usina em base horária, restrição de operação por constrained-off de usinas eólicas (detalhamento por usina e apuração por conjunto) e carga de energia diária.

**Atualização:** manual. O pipeline roda localmente, os marts são exportados para o repositório e o GitHub Actions faz o build e publica o site. Dados até {rodape_dados_ate[0].ate}.

**Código:** [github.com/PCarvalho04/ons-energy-lakehouse](https://github.com/PCarvalho04/ons-energy-lakehouse) · [Metodologia](/metodologia)

Feito com [Evidence](https://evidence.dev) · Pedro Carvalho · [LinkedIn](https://www.linkedin.com/in/pedro-carvalho-429945257)

</div>
