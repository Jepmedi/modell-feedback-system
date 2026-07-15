# =============================================================================
# analyzer/matching.py
# Fehlertolerantes Label-Matching (Tippfehler, Groß-/Kleinschreibung).
#
# Grund : exaktes String-Matching lässt Studierende an Tippfehlern
# scheitern, obwohl das Konzept richtig ist (siehe RQ2.2, Kunz & Siepermann
# ECIS 2025 - Jayal & Shepperd 2009 zeigen bis zu 45 Schreibvarianten pro
# Label). Wir nutzen difflib (Python-Standardbibliothek, keine neue
# Abhängigkeit) statt eines vollen NLP-Stacks (WordNet/Synonyme) - das
# deckt Tippfehler/Kleinvarianten ab und bleibt deterministisch. Echte
# Synonyme (z.B. "Kurs" vs. "Vorlesung") erkennt das NICHT - das übernehmen
# weiterhin die SLMs in semantic_checker.py auf qualitativer Ebene.
# =============================================================================

from difflib import SequenceMatcher

# Kalibriert an echten Tippfehler-Beispielen: Tippfehler liegen bei
# 0.85-0.96, unterschiedliche Begriffe bei <= 0.45 (siehe Commit-Notiz).
SIMILARITY_THRESHOLD = 0.82


def labels_match(a: str, b: str, threshold: float = SIMILARITY_THRESHOLD) -> bool:
    """Vergleicht zwei Labels tolerant gegenüber Tippfehlern und Groß-/Kleinschreibung."""
    a_norm = (a or "").strip().lower()
    b_norm = (b or "").strip().lower()
    if not a_norm or not b_norm:
        return False
    if a_norm == b_norm:
        return True
    return SequenceMatcher(None, a_norm, b_norm).ratio() >= threshold


def find_best_match(target: str, candidates: list, threshold: float = SIMILARITY_THRESHOLD):
    """
    Sucht unter 'candidates' das Label, das 'target' am ähnlichsten ist.

    Rückgabe : (bestes_label, ratio) oder (None, 0.0), wenn kein Kandidat
    über dem Schwellwert liegt.
    """
    target_norm = (target or "").strip().lower()
    if not target_norm:
        return None, 0.0

    best, best_ratio = None, 0.0
    for candidate in candidates:
        cand_norm = (candidate or "").strip().lower()
        if not cand_norm:
            continue
        ratio = 1.0 if cand_norm == target_norm else SequenceMatcher(None, target_norm, cand_norm).ratio()
        if ratio > best_ratio:
            best, best_ratio = candidate, ratio

    if best_ratio >= threshold:
        return best, best_ratio
    return None, 0.0
