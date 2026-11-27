"""Servidor MCP de finanças pessoais.

Oferece ferramentas de busca nas fichas informativas (o retriever do laboratório de RAG), cálculo de
juros, rendimento líquido de renda fixa e consulta de indicadores do Banco Central, além de recursos e
prompts. Roda com o transporte stdio: o cliente inicia este arquivo como um processo separado.
"""

import json
import urllib.request
from pathlib import Path
from typing import Annotated, Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
INDEX = ROOT / "chroma_financas"
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"

mcp = FastMCP("financas")

# Tabelas usadas pelas ferramentas e pelo recurso financas://tabela-ir-iof.
IR_TABLE = [(180, 22.5), (360, 20.0), (720, 17.5), (None, 15.0)]  # (até quantos dias, alíquota em %)
IOF_TABLE = [96, 93, 90, 86, 83, 80, 76, 73, 70, 66, 63, 60, 56, 53, 50, 46, 43, 40, 36, 33, 30, 26, 23, 20, 16, 13, 10, 6, 3]  # % do rendimento, dias 1 a 29


# --------------------------------------------------------------------------- índice do RAG


def get_store():
    """Abre o índice Chroma das fichas e o cria a partir de docs/ se ele ainda não existir."""
    global _store
    if _store is not None:
        return _store

    from langchain_chroma import Chroma
    from langchain_core.documents import Document
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

    class E5Embeddings(HuggingFaceEmbeddings):
        """O multilingual-e5 usa o prefixo "passage: " nos textos indexados e "query: " nas perguntas."""

        def embed_documents(self, texts):
            return super().embed_documents([f"passage: {text}" for text in texts])

        def embed_query(self, text):
            return super().embed_query(f"query: {text}")

    embeddings = E5Embeddings(model_name=EMBEDDING_MODEL, encode_kwargs={"normalize_embeddings": True})
    store = Chroma(
        collection_name="financas",
        embedding_function=embeddings,
        persist_directory=str(INDEX),
        collection_metadata={"hnsw:space": "cosine"},
    )

    # Mesmo corte e mesmos ids do laboratório de RAG: seção por seção, 700 caracteres, sobreposição 100.
    header_splitter = MarkdownHeaderTextSplitter([("#", "title"), ("##", "section")])
    body_splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=100)
    chunks, ids = [], []
    for path in sorted(DOCS.glob("*.md")):
        text = path.read_text(encoding="utf-8").rpartition("Fontes:")[0].strip()
        title = text.splitlines()[0].lstrip("# ").strip()
        count = 0
        for section in header_splitter.split_text(text):
            for piece in body_splitter.split_text(section.page_content):
                metadata = {"file": path.name, "title": section.metadata.get("title", title),
                            "section": section.metadata.get("section", ""), "chunk": count}
                chunks.append(Document(page_content=f"{metadata['title']} > {metadata['section']}\n\n{piece}", metadata=metadata))
                ids.append(f"{path.name}-{count:03d}")
                count += 1
    if set(store.get()["ids"]) != set(ids):
        store.add_documents(documents=chunks, ids=ids)
    _store = store
    return store


_store = None


# --------------------------------------------------------------------------- ferramentas


@mcp.tool()
def search_finance_docs(
    query: Annotated[str, Field(description="Pergunta ou assunto em português, como 'limite de garantia do FGC' ou 'imposto de renda do Tesouro Direto'.", min_length=3)],
    k: Annotated[int, Field(description="Quantos trechos devolver, de 1 a 8.", ge=1, le=8)] = 4,
) -> str:
    """Busca regras e conceitos de finanças pessoais do Brasil nas fichas informativas: FGC, Tesouro Direto, poupança, CDB, LCI e LCA, cartão de crédito (rotativo), reserva de emergência, orçamento e juros compostos. Use para saber o que é um produto, quais são suas regras, prazos, limites, taxas e alíquotas. Não calcula valores e não traz cotações nem taxas de hoje; para isso use get_indicator, compound_interest ou net_yield. Devolve os trechos mais parecidos com a consulta, cada um com o arquivo e a seção de origem."""
    docs = get_store().similarity_search(query, k=k)
    return "\n\n".join(f"[{doc.metadata['file']} > {doc.metadata['section']}]\n{doc.page_content}" for doc in docs)


@mcp.tool()
def compound_interest(
    principal: Annotated[float, Field(description="Valor inicial aplicado, em reais. Use 0 se só houver aportes.", ge=0)],
    monthly_rate_percent: Annotated[float, Field(description="Taxa de juros ao mês, em percentual: 1 significa 1% ao mês. Para taxa anual, converta antes.", ge=0, le=100)],
    months: Annotated[int, Field(description="Número de meses da aplicação, de 1 a 600.", ge=1, le=600)],
    monthly_deposit: Annotated[float, Field(description="Aporte feito no fim de cada mês, em reais. 0 se não houver.", ge=0)] = 0,
) -> dict:
    """Calcula o montante de uma aplicação a juros compostos, com aporte mensal opcional, SEM descontar imposto de renda nem taxas. Use para projetar poupança ou investimento ao longo de meses. Devolve o valor final, o total que saiu do bolso e o total de juros. Para o rendimento líquido de um CDB, LCI ou Tesouro com imposto, use net_yield."""
    balance = principal
    for _ in range(months):
        balance = balance * (1 + monthly_rate_percent / 100) + monthly_deposit
    invested = principal + monthly_deposit * months
    return {"final_amount": round(balance, 2), "total_invested": round(invested, 2), "interest_earned": round(balance - invested, 2)}


@mcp.tool()
def real_return(
    nominal_percent: Annotated[float, Field(description="Rentabilidade nominal por ano, em percentual: 10 significa 10% ao ano.")],
    inflation_percent: Annotated[float, Field(description="Inflação no mesmo período, em percentual: 4 significa 4% ao ano.", gt=-100)],
) -> dict:
    """Calcula a rentabilidade real, isto é, quanto uma aplicação rende acima da inflação, pela fórmula (1 + nominal) / (1 + inflação) - 1. Use quando o usuário quiser saber o ganho de poder de compra. Se não souber a inflação, consulte antes o indicador ipca_12m com get_indicator."""
    real = ((1 + nominal_percent / 100) / (1 + inflation_percent / 100) - 1) * 100
    return {"real_return_percent": round(real, 2)}


@mcp.tool()
def net_yield(
    principal: Annotated[float, Field(description="Valor aplicado, em reais.", gt=0)],
    annual_rate_percent: Annotated[float, Field(description="Taxa bruta ao ano, em percentual: 12 significa 12% ao ano. Para um produto a X% do CDI, multiplique X% pelo CDI anual (use get_indicator('cdi')).", ge=0)],
    days: Annotated[int, Field(description="Prazo da aplicação em dias corridos, de 1 a 3650.", ge=1, le=3650)],
    product: Annotated[Literal["cdb", "tesouro", "lci", "lca", "poupanca"], Field(description="Tipo de aplicação, que define a tributação: cdb e tesouro pagam IR regressivo; lci, lca e poupanca são isentos de IR para pessoa física.")],
) -> dict:
    """Calcula o rendimento líquido de uma aplicação de renda fixa depois do IOF (resgate com menos de 30 dias) e do imposto de renda regressivo (22,5% até 180 dias, 20% até 360, 17,5% até 720 e 15% acima). Use para saber quanto sobra no bolso em um CDB, Tesouro, LCI, LCA ou poupança em um prazo, ou para comparar produtos. Devolve o rendimento bruto, o IOF, o IR, o rendimento líquido e o valor final. Não inclui a taxa de custódia do Tesouro Direto."""
    gross = principal * ((1 + annual_rate_percent / 100) ** (days / 365) - 1)
    iof_rate = IOF_TABLE[days - 1] if days < 30 and product in ("cdb", "tesouro", "lci") else 0
    iof = gross * iof_rate / 100
    ir_rate = 0.0
    if product in ("cdb", "tesouro"):
        ir_rate = next(rate for limit, rate in IR_TABLE if limit is None or days <= limit)
    ir = (gross - iof) * ir_rate / 100
    net = gross - iof - ir
    return {
        "gross_yield": round(gross, 2), "iof_rate_percent": iof_rate, "iof": round(iof, 2),
        "ir_rate_percent": ir_rate, "ir": round(ir, 2), "net_yield": round(net, 2),
        "final_amount": round(principal + net, 2), "net_return_percent": round(net / principal * 100, 2),
    }


SERIES = {"selic": 432, "cdi": 4389, "ipca_12m": 13522}
SERIES_LABEL = {"selic": "Meta da taxa Selic (% ao ano)", "cdi": "CDI anualizado (% ao ano)", "ipca_12m": "IPCA acumulado em 12 meses (%)"}


@mcp.tool()
def get_indicator(
    name: Annotated[Literal["selic", "cdi", "ipca_12m"], Field(description="Indicador: selic (meta da Selic), cdi (CDI anualizado) ou ipca_12m (inflação em 12 meses).")],
) -> str:
    """Consulta na API pública do Banco Central o valor mais recente de um indicador econômico brasileiro: Selic, CDI ou IPCA em 12 meses. Use quando a pergunta depender de uma taxa de hoje, que as fichas informativas não trazem. Devolve o valor e a data de referência."""
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{SERIES[name]}/dados/ultimos/1?formato=json"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=20) as response:
            row = json.load(response)[0]
    except Exception as error:
        raise ToolError(f"Não consegui consultar o Banco Central agora ({type(error).__name__}). Tente de novo ou peça o valor ao usuário.")
    return f"{SERIES_LABEL[name]}: {row['valor']} (referência {row['data']})"


# --------------------------------------------------------------------------- recursos


GLOSSARY = """# Glossário de finanças pessoais

- Selic: taxa básica de juros da economia, definida pelo Copom do Banco Central. Referência para o Tesouro Selic e para a poupança.
- CDI: taxa dos empréstimos entre bancos, muito próxima da Selic. CDBs e LCIs pós-fixados pagam um percentual do CDI.
- IPCA: índice oficial de inflação. O Tesouro IPCA+ paga a inflação mais uma taxa fixa.
- TR: Taxa Referencial, parte do rendimento da poupança.
- FGC: Fundo Garantidor de Créditos, que devolve até R$ 250 mil por CPF por conglomerado se o banco quebrar.
- IOF: imposto cobrado sobre o rendimento de resgates com menos de 30 dias.
- Come-cotas: antecipação de imposto de fundos de investimento, em maio e novembro.
- Liquidez: rapidez com que se transforma a aplicação em dinheiro sem perda.
- Rotativo: crédito automático quando a fatura do cartão é paga parcialmente.
"""


@mcp.resource("financas://glossario")
def glossary() -> str:
    """Glossário com os termos básicos de finanças pessoais usados nas fichas: Selic, CDI, IPCA, TR, FGC, IOF, come-cotas, liquidez e rotativo."""
    return GLOSSARY


@mcp.resource("financas://tabela-ir-iof")
def tax_table() -> str:
    """Tabelas de imposto de renda regressivo e de IOF sobre o rendimento da renda fixa, usadas por net_yield."""
    ir = "\n".join(f"- até {limit} dias: {rate}%" if limit else f"- acima de 720 dias: {rate}%" for limit, rate in IR_TABLE)
    iof = ", ".join(f"dia {day}: {rate}%" for day, rate in enumerate(IOF_TABLE, 1) if day in (1, 10, 15, 20, 29))
    return f"# Imposto de renda regressivo (sobre o rendimento)\n{ir}\n\n# IOF sobre o rendimento (resgate antes de 30 dias)\n{iof}; a partir do dia 30: 0%\n"


@mcp.resource("financas://ficha/{name}")
def fact_sheet(name: str) -> str:
    """Texto completo de uma ficha informativa pelo nome do arquivo sem extensão: fgc, tesouro-direto, poupanca, renda-fixa-bancaria, cartao-de-credito ou orcamento-e-reserva."""
    path = DOCS / f"{Path(name).name}.md"
    if not path.exists():
        valid = ", ".join(p.stem for p in sorted(DOCS.glob("*.md")))
        raise ValueError(f"Ficha '{name}' não existe. Fichas disponíveis: {valid}")
    return path.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- prompts


@mcp.prompt()
def plan_savings(goal: str, target_amount: str, months: str) -> str:
    """Pede um plano para juntar um valor em um prazo, com aporte mensal necessário e onde guardar o dinheiro."""
    return f"""Monte um plano para o objetivo "{goal}": juntar R$ {target_amount} em {months} meses.
Use compound_interest para calcular o aporte mensal necessário em uma aplicação de baixo risco e liquidez adequada ao prazo, e search_finance_docs para justificar a escolha do produto (garantia do FGC, liquidez e imposto).
Responda com o aporte mensal, o produto sugerido, o rendimento estimado e dois cuidados."""


@mcp.prompt()
def explain_product(product: str, audience: str = "iniciante") -> str:
    """Pede a explicação de um produto financeiro com linguagem adequada a um público."""
    return f"""Explique "{product}" para um {audience}, em português e em no máximo cinco frases.
Consulte search_finance_docs antes de responder, cite a ficha de onde saiu cada regra e diga se o produto tem garantia do FGC."""


if __name__ == "__main__":
    mcp.run(show_banner=False)
