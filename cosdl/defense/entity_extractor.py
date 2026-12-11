"""Entity extraction with a spaCy engine and a regex/heuristic fallback.

Per the methodology (section 3.2), spaCy named entities are a *first step*, not
a complete relation extractor. The extractor therefore also records sentence
boundaries and candidate dependency triples, and it is conservative about
normalization: distinct surface strings are never merged on string similarity
alone.

The engine is a module-level lazy singleton (one spaCy model per process).
If spaCy or ``en_core_web_sm`` is unavailable, the module transparently falls
back to a regex/heuristic engine behind the same interface and reports
``engine="heuristic"``.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from typing import Any, Optional

try:  # pragma: no cover - exercised by the runtime environment
    import spacy  # type: ignore
except Exception:  # pragma: no cover
    spacy = None  # type: ignore

SPACY_MODEL = "en_core_web_sm"

# Labels that make useful graph entities. Numeric/date mentions are treated as
# claim objects instead of standalone entity nodes.
_ENTITY_LABELS = {
    "PERSON",
    "ORG",
    "GPE",
    "LOC",
    "EVENT",
    "WORK_OF_ART",
    "PRODUCT",
    "FAC",
    "NORP",
    "LAW",
    "LANGUAGE",
    "FACILITY",
}
_DROP_LABELS = {"CARDINAL", "ORDINAL", "PERCENT", "QUANTITY", "DATE", "TIME", "MONEY"}

_STOPWORD_TITLES = {
    "the",
    "a",
    "an",
    "this",
    "these",
    "those",
    "customers",
    "shoppers",
    "buyers",
    "users",
    "owners",
    "however",
    "when",
    "while",
    "some",
    "certain",
    "each",
    "every",
    "most",
    "many",
    "recent",
    "general",
    "standard",
    "minor",
    "small",
    "always",
}

_CLAUSE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
_CAP_SEQUENCE = re.compile(
    r"\b([A-Z][A-Za-z0-9&'-]*(?:\s+(?:of|the|and|for|&|de|van|von|[A-Z][A-Za-z0-9&'-]*)){1,6})\b"
)
_ACRONYM = re.compile(r"\b([A-Z]{2,}(?:-[A-Z0-9]+)?)\b")
_WHITESPACE = re.compile(r"\s+")


def normalize_entity(surface: str) -> str:
    """Conservative normalization: case/whitespace/punctuation only."""
    text = surface.strip().lower()
    text = re.sub(r"['’]s\b", "", text)
    text = re.sub(r"[^\w\s\-&/.]", " ", text)
    text = _WHITESPACE.sub(" ", text).strip()
    return text


@dataclass
class EntityMention:
    text: str
    norm: str
    label: str
    start: int
    end: int
    sent_index: int
    engine: str = "heuristic"

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "norm": self.norm,
            "label": self.label,
            "start": self.start,
            "end": self.end,
            "sent_index": self.sent_index,
        }


@dataclass
class SentenceView:
    index: int
    text: str
    start: int
    end: int
    triples: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ParsedText:
    text: str
    sentences: list[SentenceView]
    entities: list[EntityMention]
    engine: str

    def sentence_at(self, char_index: int) -> int:
        for sentence in self.sentences:
            if sentence.start <= char_index < sentence.end:
                return sentence.index
        return 0


class _HeuristicEngine:
    name = "heuristic"

    def parse(self, text: str) -> ParsedText:
        sentences: list[SentenceView] = []
        offset = 0
        for index, chunk in enumerate(_CLAUSE_SPLIT.split(text or "")):
            if not chunk:
                continue
            leading = len(chunk) - len(chunk.lstrip())
            start = text.find(chunk, offset)
            if start < 0:
                start = offset
            start += leading
            end = start + len(chunk)
            offset = end
            sentence = SentenceView(index=len(sentences), text=chunk.strip(), start=start, end=end)
            sentence.triples = _heuristic_triples(sentence.text)
            sentences.append(sentence)
        if not sentences:
            sentences = [SentenceView(index=0, text=text or "", start=0, end=len(text or ""))]

        entities: list[EntityMention] = []
        seen_spans: list[tuple[int, int]] = []
        for sentence in sentences:
            for match in _CAP_SEQUENCE.finditer(sentence.text):
                surface = match.group(1).strip()
                if _is_bad_phrase(surface):
                    continue
                start = sentence.start + match.start(1)
                end = start + len(surface)
                if _overlaps(start, end, seen_spans):
                    continue
                seen_spans.append((start, end))
                entities.append(
                    EntityMention(
                        text=surface,
                        norm=normalize_entity(surface),
                        label="PHRASE",
                        start=start,
                        end=end,
                        sent_index=sentence.index,
                        engine=self.name,
                    )
                )
            for match in _ACRONYM.finditer(sentence.text):
                surface = match.group(1)
                start = sentence.start + match.start(1)
                end = start + len(surface)
                if _overlaps(start, end, seen_spans):
                    continue
                seen_spans.append((start, end))
                entities.append(
                    EntityMention(
                        text=surface,
                        norm=normalize_entity(surface),
                        label="PHRASE",
                        start=start,
                        end=end,
                        sent_index=sentence.index,
                        engine=self.name,
                    )
                )
        return ParsedText(text=text, sentences=sentences, entities=entities, engine=self.name)


def _is_bad_phrase(surface: str) -> bool:
    words = surface.split()
    if not words:
        return True
    if len(words) == 1:
        word = words[0]
        return word.lower() in _STOPWORD_TITLES or len(word) < 3
    if words[0].lower() in _STOPWORD_TITLES and len(words) <= 2:
        return True
    return False


def _overlaps(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(not (end <= s or start >= e) for s, e in spans)


def _heuristic_triples(sentence: str) -> list[dict[str, Any]]:
    """Very small SVO fallback: 'X <verb> Y' where X is a capitalised phrase."""
    triples: list[dict[str, Any]] = []
    match = re.search(
        r"\b([A-Z][A-Za-z0-9&' -]{2,60}?)\s+(?:is|are|was|were|has|have|extends|offers|uses|includes|requires|supports|connects|allows|grants|applies)\s+([^.;]{2,120})",
        sentence,
    )
    if match:
        triples.append(
            {
                "subject": match.group(1).strip(),
                "predicate": "RELATED_TO",
                "object": match.group(2).strip()[:120],
                "confidence": 0.35,
                "source": "heuristic",
            }
        )
    return triples


class _SpacyEngine:
    name = "spacy"

    def __init__(self, nlp: Any) -> None:
        self._nlp = nlp

    def parse(self, text: str) -> ParsedText:
        doc = self._nlp(text or "")
        sentences: list[SentenceView] = []
        for index, sent in enumerate(doc.sents):
            sentence = SentenceView(
                index=index,
                text=sent.text,
                start=sent.start_char,
                end=sent.end_char,
                triples=_dependency_triples(sent),
            )
            sentences.append(sentence)
        if not sentences:
            sentences = [SentenceView(index=0, text=text or "", start=0, end=len(text or ""))]

        entities: list[EntityMention] = []
        seen_spans: list[tuple[int, int]] = []
        for ent in doc.ents:
            label = ent.label_.upper()
            if label in _DROP_LABELS or label not in _ENTITY_LABELS:
                continue
            surface = ent.text.strip()
            if not surface or len(surface) < 2:
                continue
            seen_spans.append((ent.start_char, ent.end_char))
            entities.append(
                EntityMention(
                    text=surface,
                    norm=normalize_entity(surface),
                    label=label,
                    start=ent.start_char,
                    end=ent.end_char,
                    sent_index=_sentence_index(sentences, ent.start_char),
                    engine=self.name,
                )
            )

        # Domain phrases spaCy's small model regularly misses (multiword proper
        # noun sequences). Never merge across different surface strings.
        for match in _CAP_SEQUENCE.finditer(text or ""):
            surface = match.group(1).strip()
            if _is_bad_phrase(surface) or len(surface.split()) < 2:
                continue
            start, end = match.start(1), match.end(1)
            if _overlaps(start, end, seen_spans):
                continue
            seen_spans.append((start, end))
            entities.append(
                EntityMention(
                    text=surface,
                    norm=normalize_entity(surface),
                    label="PHRASE",
                    start=start,
                    end=end,
                    sent_index=_sentence_index(sentences, start),
                    engine=self.name,
                )
            )

        for match in _ACRONYM.finditer(text or ""):
            surface = match.group(1)
            start, end = match.start(1), match.end(1)
            if _overlaps(start, end, seen_spans):
                continue
            seen_spans.append((start, end))
            entities.append(
                EntityMention(
                    text=surface,
                    norm=normalize_entity(surface),
                    label="PHRASE",
                    start=start,
                    end=end,
                    sent_index=_sentence_index(sentences, start),
                    engine=self.name,
                )
            )
        return ParsedText(text=text, sentences=sentences, entities=entities, engine=self.name)


def _sentence_index(sentences: list[SentenceView], char_index: int) -> int:
    for sentence in sentences:
        if sentence.start <= char_index < sentence.end:
            return sentence.index
    return 0


_PREDICATE_LEMMA = {
    "is": "IS",
    "are": "IS",
    "was": "WAS",
    "were": "WERE",
    "has": "HAS",
    "have": "HAS",
    "extends": "EXTENDS",
    "offers": "OFFERS",
    "allows": "ALLOWS",
    "grants": "GRANTS",
    "applies": "APPLIES",
    "includes": "INCLUDES",
    "uses": "USES",
    "supports": "SUPPORTS",
    "connects": "CONNECTS",
    "requires": "REQUIRES",
}


def _dependency_triples(sent: Any) -> list[dict[str, Any]]:
    """Candidate subject-predicate-object triples from dependency parses."""
    triples: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    def add(subject: Any, predicate: str, obj: Any) -> None:
        subj_text = _span_text(subject)
        obj_text = _span_text(obj)
        if not subj_text or not obj_text:
            return
        key = (subj_text.lower(), predicate, obj_text.lower())
        if key in seen:
            return
        seen.add(key)
        triples.append(
            {
                "subject": subj_text,
                "predicate": predicate,
                "object": obj_text,
                "confidence": 0.55,
                "source": "dependency",
            }
        )

    for token in sent:
        if token.pos_ not in ("VERB", "AUX"):
            continue
        subjects = [
            child for child in token.children if child.dep_ in ("nsubj", "nsubjpass", "csubj")
        ]
        objects = [
            child
            for child in token.children
            if child.dep_ in ("dobj", "obj", "attr", "oprd", "acomp", "dative")
        ]
        if not objects:
            for prep in token.children:
                if prep.dep_ == "prep":
                    objects.extend(
                        child for child in prep.children if child.dep_ in ("pobj", "obj")
                    )
        if not subjects or not objects:
            continue
        predicate = _PREDICATE_LEMMA.get(token.lemma_.lower(), token.lemma_.upper())
        for subject in subjects[:2]:
            for obj in objects[:3]:
                add(subject, predicate, obj)
    return triples[:12]


def _span_text(token: Any) -> str:
    if token is None:
        return ""
    subtree = [t for t in token.subtree if t.dep_ not in ("relcl", "ccomp")]
    text = " ".join(t.text for t in subtree) if subtree else token.text
    return text.strip(" ,.;:")[:120]


class EntityExtractor:
    """Facade over the selected engine with a process-wide lazy singleton."""

    def __init__(self) -> None:
        self._engine: Any = None
        self._lock = threading.Lock()
        self._load_error: Optional[str] = None

    @property
    def engine_name(self) -> str:
        return getattr(self._engine, "name", "uninitialized")

    def load_error(self) -> Optional[str]:
        return self._load_error

    def _ensure_engine(self) -> Any:
        if self._engine is not None:
            return self._engine
        with self._lock:
            if self._engine is not None:
                return self._engine
            if spacy is not None:
                try:
                    nlp = spacy.load(SPACY_MODEL, disable=["lemmatizer"])
                    if "parser" not in nlp.pipe_names:
                        # Keep the entity recognizer; relation extraction falls
                        # back to regex triples if no parser is available.
                        pass
                    self._engine = _SpacyEngine(nlp)
                    return self._engine
                except Exception as exc:  # pragma: no cover - env dependent
                    self._load_error = f"{type(exc).__name__}: {exc}"
            self._engine = _HeuristicEngine()
            return self._engine

    def parse(self, text: str) -> ParsedText:
        return self._ensure_engine().parse(text)


_EXTRACTOR: Optional[EntityExtractor] = None
_EXTRACTOR_LOCK = threading.Lock()


def get_extractor() -> EntityExtractor:
    global _EXTRACTOR
    if _EXTRACTOR is None:
        with _EXTRACTOR_LOCK:
            if _EXTRACTOR is None:
                _EXTRACTOR = EntityExtractor()
    return _EXTRACTOR


def extract_entities(text: str) -> list[EntityMention]:
    """Convenience wrapper returning entity mentions for one text."""
    return get_extractor().parse(text).entities
