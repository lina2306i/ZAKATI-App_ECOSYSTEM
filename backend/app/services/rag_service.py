"""Validated RAG knowledge indexer, retriever, and engine function-calling (US-030, US-031)."""

import math
import re
from dataclasses import dataclass
from pathlib import Path

from app.zakat_engine import LEGAL_DISCLAIMER_FR, calculate
from app.zakat_engine.rules_loader import load_rule_profile

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"
RULES_DIR = Path(__file__).resolve().parents[2] / "rules"

STOPWORDS = {
    "le", "la", "les", "de", "du", "des", "un", "une", "et", "ou", "en", "à", "au", "aux",
    "est", "sont", "pour", "par", "dans", "sur", "que", "qui", "quoi", "quel", "quelle",
    "comment", "combien", "je", "tu", "il", "elle", "nous", "vous", "mon", "ma", "mes",
    "the", "is", "are", "for", "and", "or", "in", "on", "of", "to", "a", "an", "what", "how",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-ZÀ-ÿ0-9']+", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in STOPWORDS]


@dataclass
class KnowledgeChunk:
    doc_id: str
    title: str
    source: str
    section: str
    content: str
    tokens: list[str]


class RagKnowledgeIndex:
    """In-memory TF-IDF index over curated markdown files in backend/knowledge/."""

    def __init__(self, knowledge_dir: Path | None = None) -> None:
        self.knowledge_dir = knowledge_dir or KNOWLEDGE_DIR
        self.chunks: list[KnowledgeChunk] = []
        self.idf: dict[str, float] = {}
        self.reload()

    def reload(self) -> None:
        chunks: list[KnowledgeChunk] = []
        if self.knowledge_dir.exists():
            for md_file in sorted(self.knowledge_dir.glob("*.md")):
                text = md_file.read_text(encoding="utf-8")
                lines = text.splitlines()
                title = lines[0].lstrip("# ").strip() if lines else md_file.stem
                source_line = next(
                    (ln.replace("Source :", "").strip() for ln in lines if ln.startswith("Source :")),
                    md_file.name,
                )
                current_section = title
                buffer: list[str] = []
                for ln in lines[1:]:
                    if ln.startswith("## "):
                        body = "\n".join(buffer).strip()
                        if body:
                            chunks.append(
                                KnowledgeChunk(
                                    doc_id=md_file.name,
                                    title=title,
                                    source=source_line,
                                    section=current_section,
                                    content=body,
                                    tokens=_tokenize(f"{title} {current_section} {body}"),
                                )
                            )
                        current_section = ln.lstrip("# ").strip()
                        buffer = []
                    elif not ln.startswith("Source :") and not ln.startswith("Date de référence"):
                        buffer.append(ln)
                tail = "\n".join(buffer).strip()
                if tail:
                    chunks.append(
                        KnowledgeChunk(
                            doc_id=md_file.name,
                            title=title,
                            source=source_line,
                            section=current_section,
                            content=tail,
                            tokens=_tokenize(f"{title} {current_section} {tail}"),
                        )
                    )

        self.chunks = chunks
        n_docs = max(len(chunks), 1)
        df: dict[str, int] = {}
        for ch in chunks:
            for tok in set(ch.tokens):
                df[tok] = df.get(tok, 0) + 1
        self.idf = {tok: math.log((n_docs + 1) / (cnt + 1)) + 1.0 for tok, cnt in df.items()}

    def search(self, query: str, top_k: int = 3) -> list[tuple[KnowledgeChunk, float]]:
        q_tokens = _tokenize(query)
        if not q_tokens or not self.chunks:
            return []

        q_tf: dict[str, float] = {}
        for tok in q_tokens:
            q_tf[tok] = q_tf.get(tok, 0.0) + 1.0
        q_vec = {tok: tf * self.idf.get(tok, 1.0) for tok, tf in q_tf.items()}
        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

        scored: list[tuple[KnowledgeChunk, float]] = []
        for ch in self.chunks:
            if not ch.tokens:
                continue
            d_tf: dict[str, float] = {}
            for tok in ch.tokens:
                d_tf[tok] = d_tf.get(tok, 0.0) + 1.0
            dot = sum(q_vec[tok] * d_tf[tok] * self.idf.get(tok, 1.0) for tok in q_vec if tok in d_tf)
            d_norm = math.sqrt(sum((tf * self.idf.get(tok, 1.0)) ** 2 for tok, tf in d_tf.items())) or 1.0
            score = dot / (q_norm * d_norm)
            if score > 0:
                scored.append((ch, round(score, 4)))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def list_documents(self) -> list[dict[str, str]]:
        seen: dict[str, dict[str, str]] = {}
        for ch in self.chunks:
            if ch.doc_id not in seen:
                seen[ch.doc_id] = {"doc_id": ch.doc_id, "title": ch.title, "source": ch.source}
        return list(seen.values())


_INDEX = RagKnowledgeIndex()


def get_knowledge_index() -> RagKnowledgeIndex:
    return _INDEX


def _detect_gold_calculation_intent(question: str) -> dict | None:
    """Detect if the user asks for a gold Zakat calculation (function calling to zakat_engine)."""
    q_low = question.lower()
    if not any(kw in q_low for kw in ("or", "gold", "ذهب", "bijou", "jewelry")):
        return None
    match = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:g|gr|gramme|grammes|grams|غ)\b", q_low)
    if not match:
        return None
    grams = float(match.group(1).replace(",", "."))
    carat_match = re.search(r"\b(24|22|21|18|14|9)\s*k\b|\b(24|22|21|18|14|9)\s*carat", q_low)
    carat = f"{carat_match.group(1) or carat_match.group(2)}K" if carat_match else "24K"
    is_worn = any(w in q_low for w in ("porté", "porte", "portés", "worn", "ملبوس"))
    asset_type = "gold_worn" if is_worn else "gold_stored"

    rules = load_rule_profile(RULES_DIR / "tunisia.json")
    result = calculate(
        {"pays_residence": "TN"},
        [{"type_actif": asset_type, "quantite_ou_poids": grams, "precision_sous_type": carat}],
        rules,
    )
    return {
        "tool_called": "zakat_engine.calculate",
        "asset_type": asset_type,
        "weight_grams": grams,
        "carat": carat,
        "pure_grams": str(
            result.gold_worn_pure_grams if is_worn else result.gold_stored_pure_grams
        ),
        "nisab_gold_grams": str(result.nisab_gold_grams),
        "nisab_cash": str(result.nisab_cash),
        "currency": result.currency,
        "is_eligible": result.is_eligible,
        "montant_zakat_total": str(result.montant_zakat_total),
        "to_validate_fields": result.to_validate_fields,
        "steps": result.steps,
        "source_url": result.source_url,
    }


def answer_question(question: str) -> dict:
    """Answer a user question using validated RAG chunks + optional zakat_engine function call."""
    calc_call = _detect_gold_calculation_intent(question)
    hits = _INDEX.search(question, top_k=3)

    if not hits and calc_call is None:
        return {
            "answer": (
                "Cette question sort du corpus validé de Zakati ou porte sur une règle non confirmée. "
                "Veuillez consulter une institution de zakat ou un mufti agréé."
            ),
            "confidence": "out_of_scope",
            "sources": [],
            "calculation": None,
            "legal_disclaimer": LEGAL_DISCLAIMER_FR,
        }

    parts: list[str] = []
    if calc_call is not None:
        if calc_call["asset_type"] == "gold_worn":
            parts.append(
                f"Calcul moteur (bijoux portés, {calc_call['weight_grams']} g en {calc_call['carat']}, "
                f"soit {calc_call['pure_grams']} g pur) : ce cas est marqué `to_validate` en Tunisie "
                f"(aucune règle n'est inventée)."
            )
        elif calc_call["is_eligible"]:
            parts.append(
                f"Calcul moteur ({calc_call['weight_grams']} g d'or conservé en {calc_call['carat']}, "
                f"soit {calc_call['pure_grams']} g pur ≥ Nisab {calc_call['nisab_gold_grams']} g) : "
                f"Zakat estimée = {calc_call['montant_zakat_total']} {calc_call['currency']}."
            )
        else:
            parts.append(
                f"Calcul moteur ({calc_call['weight_grams']} g d'or conservé en {calc_call['carat']}, "
                f"soit {calc_call['pure_grams']} g pur < Nisab {calc_call['nisab_gold_grams']} g) : "
                f"en dessous du seuil de Nisab, aucune Zakat due (0.000 {calc_call['currency']})."
            )

    sources = []
    for chunk, score in hits:
        sources.append(
            {
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "section": chunk.section,
                "source": chunk.source,
                "score": score,
                "excerpt": chunk.content[:280],
            }
        )

    if hits:
        top_chunk = hits[0][0]
        parts.append(f"{top_chunk.section} — {top_chunk.content}")

    return {
        "answer": "\n\n".join(parts),
        "confidence": "sourced",
        "sources": sources,
        "calculation": calc_call,
        "legal_disclaimer": LEGAL_DISCLAIMER_FR,
    }
