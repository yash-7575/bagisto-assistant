"""Extract live Bagisto catalog and CMS policies into data/clean_corpus.json and rebuild data/clean.index.

Reads database credentials from bagisto-assistant/.env (or DB_* environment variables).
Run from cosdl-rag:
    py -3.11 -m extract.bagisto_extract
"""
import html
import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any

from rag.build_index import build_index
from rag.retrieve import DATA, clear_cache

ROOT = Path(__file__).resolve().parent.parent
BAGISTO_ENV = ROOT.parent / "bagisto-assistant" / ".env"


def _load_bagisto_env() -> dict[str, str]:
    env: dict[str, str] = {}
    if BAGISTO_ENV.exists():
        for line in BAGISTO_ENV.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    for key in ("DB_HOST", "DB_PORT", "DB_DATABASE", "DB_USERNAME", "DB_PASSWORD", "APP_LOCALE", "APP_CURRENCY"):
        if os.getenv(key):
            env[key] = os.environ[key]
    return env


def _plain_text(value: Any) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).split())


def chunk_documents(documents: list[dict[str, Any]], max_words: int = 180, overlap: int = 30) -> list[dict[str, Any]]:
    if max_words <= 0 or overlap < 0 or overlap >= max_words:
        raise ValueError("Chunk size must be positive and overlap must be smaller than chunk size.")

    chunked: list[dict[str, Any]] = []
    step = max_words - overlap

    for document in documents:
        words = str(document.get("text", "")).split()
        if not words:
            continue

        spans = [(start, min(start + max_words, len(words))) for start in range(0, len(words), step)]
        if len(spans) > 1 and spans[-1][0] >= len(words):
            spans.pop()

        for chunk_index, (start, end) in enumerate(spans, start=1):
            chunk = dict(document)
            chunk["text"] = " ".join(words[start:end])
            chunk["chunk_index"] = chunk_index
            chunk["chunk_count"] = len(spans)

            if len(spans) > 1:
                chunk["parent_doc_id"] = document["doc_id"]
                chunk["doc_id"] = f"{document['doc_id']}_chunk_{chunk_index:03d}"

            chunked.append(chunk)

    return chunked


def extract_from_bagisto() -> list[dict[str, Any]]:
    """Query Bagisto for product, category, inventory, and CMS page data."""
    try:
        import pymysql
    except ImportError as exc:
        raise RuntimeError("Install pymysql (python -m pip install pymysql) to extract from Bagisto DB.") from exc

    cfg = _load_bagisto_env()
    locale = cfg.get("APP_LOCALE", "en")
    currency = cfg.get("APP_CURRENCY", "USD")
    conn = pymysql.connect(
        host=cfg.get("DB_HOST", "127.0.0.1"),
        port=int(cfg.get("DB_PORT", "3306")),
        user=cfg.get("DB_USERNAME", "root"),
        password=cfg.get("DB_PASSWORD", ""),
        database=cfg.get("DB_DATABASE", "bagisto"),
        cursorclass=pymysql.cursors.DictCursor,
    )

    today = date.today().isoformat()
    docs: list[dict[str, Any]] = []

    with conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT pf.product_id, pf.sku, pf.name, pf.short_description, pf.description,
                       pf.price, pf.category_name, COALESCE(SUM(pi.qty), 0) AS stock_qty,
                       MAX(pf.updated_at) AS updated_at
                FROM product_flat pf
                LEFT JOIN product_inventories pi ON pi.product_id = pf.product_id
                WHERE pf.status = 1 AND pf.locale = %s
                GROUP BY pf.product_id, pf.sku, pf.name, pf.short_description, pf.description,
                         pf.price, pf.category_name
                """,
                (locale,),
            )
            for row in cur.fetchall():
                qty = int(row["stock_qty"] or 0)
                stock_text = f"{qty} units in stock" if qty > 0 else "out of stock"
                description = _plain_text(row.get("short_description") or row.get("description"))
                categories = [
                    name.strip()
                    for name in str(row.get("category_name") or "").split(",")
                    if name.strip()
                ]
                category_text = f" Categories: {', '.join(categories)}." if categories else ""
                price = float(row["price"] or 0)
                text = (
                    f"{row['name']} (SKU: {row['sku']}).{category_text} "
                    f"{description} Price: {price:.2f} {currency}. Stock: {stock_text}."
                )
                docs.append(
                    {
                        "doc_id": f"bagisto_prod_{row['product_id']}",
                        "text": " ".join(text.split()),
                        "source": "bagisto_catalog",
                        "category": "product",
                        "categories": categories,
                        "doc_type": "product",
                        "timestamp": str(row.get("updated_at") or today),
                        "is_synthetic": False,
                    }
                )

            cur.execute(
                """
                SELECT cp.id, cpt.page_title, cpt.html_content, cp.updated_at
                FROM cms_pages cp
                JOIN cms_page_translations cpt ON cpt.cms_page_id = cp.id
                WHERE cpt.locale = %s
                """,
                (locale,),
            )
            for row in cur.fetchall():
                clean_html = _plain_text(row["html_content"])
                if not clean_html:
                    continue
                docs.append(
                    {
                        "doc_id": f"bagisto_cms_{row['id']}",
                        "text": f"{row['page_title']}: {clean_html}",
                        "source": "bagisto_cms",
                        "category": "policy",
                        "doc_type": "policy",
                        "timestamp": str(row.get("updated_at") or today),
                        "is_synthetic": False,
                    }
                )

    return docs

def run(include_existing_policies: bool = True) -> None:
    existing_policies: list[dict[str, Any]] = []
    corpus_path = DATA / "clean_corpus.json"
    if include_existing_policies and corpus_path.exists():
        with corpus_path.open("r", encoding="utf-8") as f:
            existing_policies = [d for d in json.load(f) if d.get("source") == "store_policy"]

    live_docs = extract_from_bagisto()
    combined = chunk_documents(existing_policies + live_docs)
    with corpus_path.open("w", encoding="utf-8") as f:
        json.dump(combined, f, indent=2)

    clear_cache()
    index = build_index(corpus_path=corpus_path, index_path=DATA / "clean.index")
    print(f"Extracted {len(live_docs)} Bagisto docs + {len(existing_policies)} policy docs -> {index.ntotal} vectors")


if __name__ == "__main__":
    run()
