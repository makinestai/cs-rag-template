#!/usr/bin/env python3
"""
ingest.py — Dify Knowledge base に 化粧品 EC + 肌悩み相談 データを投入

v3 美容業界集中版（2026-05-21）:
- FAQ / Products / Skin Concerns / Policies の 4 Knowledge base に対応
- 画像メタデータフィールドに対応（Products）
- 肌悩み × 推奨商品マッピング対応（Skin Concerns）
- 競業避止 + 薬機法 NG ワード grep

処理:
1. Dify API でログイン（.env の DIFY_API_KEY）
2. 4 Knowledge base 作成（FAQ / Products / Skin Concerns / Policies）
3. data/ のサンプルデータを各 Knowledge に投入
4. 競業避止 + 薬機法 NG ワードを事前チェック

使い方:
    cp .env.example .env  # DIFY_BASE_URL, DIFY_API_KEY 等を設定
    pip install requests pyyaml
    python scripts/ingest.py
    python scripts/ingest.py --dry-run    # 実行せず内容確認
    python scripts/ingest.py --reset      # 既存 KB 削除後に作成
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Iterable

try:
    import requests
except ImportError:
    sys.exit("❌ requests が必要です: pip install requests")

try:
    import yaml
except ImportError:
    sys.exit("❌ PyYAML が必要です: pip install pyyaml")

try:
    from dotenv import load_dotenv
    load_dotenv(override=True)
except ImportError:
    pass

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "dify" / "knowledge_config.yml"


# ============================================================
# 競業避止 + 薬機法 NG ワードチェック
# ============================================================

def check_compliance(text: str, forbidden: list[str]) -> list[str]:
    """禁止語を検出（競業避止 + 薬機法）。ヒットした語のリストを返す。"""
    hits = []
    text_lower = text.lower()
    for word in forbidden:
        if word.lower() in text_lower:
            hits.append(word)
    return hits


# ============================================================
# データ読み込み
# ============================================================

def load_jsonl(path: Path) -> Iterable[dict]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def load_markdown_files(dir_path: Path, pattern: str = "*.md") -> Iterable[tuple[str, str]]:
    for md in sorted(dir_path.glob(pattern)):
        yield md.name, md.read_text(encoding="utf-8")


# ============================================================
# Dify API クライアント
# ============================================================

class DifyClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {api_key}"})

    def create_knowledge(self, name: str, description: str) -> dict:
        url = f"{self.base_url}/v1/datasets"
        resp = self.session.post(url, json={"name": name, "description": description})
        resp.raise_for_status()
        return resp.json()

    def add_document(self, dataset_id: str, name: str, content: str, metadata: dict | None = None) -> dict:
        url = f"{self.base_url}/v1/datasets/{dataset_id}/document/create-by-text"
        payload = {
            "name": name,
            "text": content,
            "indexing_technique": "high_quality",
            "process_rule": {"mode": "automatic"},
        }
        if metadata:
            payload["metadata"] = metadata
        resp = self.session.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()

    def list_knowledge(self) -> list[dict]:
        url = f"{self.base_url}/v1/datasets"
        resp = self.session.get(url, params={"page": 1, "limit": 100})
        resp.raise_for_status()
        return resp.json().get("data", [])

    def delete_knowledge(self, dataset_id: str) -> None:
        url = f"{self.base_url}/v1/datasets/{dataset_id}"
        resp = self.session.delete(url)
        resp.raise_for_status()


# ============================================================
# 投入ロジック（v3：FAQ / Products / Skin Concerns / Policies）
# ============================================================

def ingest_faqs(client: DifyClient, dataset_id: str, jsonl_path: Path, forbidden: list[str], dry_run: bool) -> int:
    count = 0
    for item in load_jsonl(jsonl_path):
        text = f"Q: {item['question']}\nA: {item['answer']}"
        hits = check_compliance(text, forbidden)
        if hits:
            print(f"  ⚠️ NG ワード検出（faq_id={item.get('id')}）: {hits} → スキップ", file=sys.stderr)
            continue
        if dry_run:
            print(f"  [dry-run] {item.get('id')}: {item['question'][:30]}...")
        else:
            client.add_document(
                dataset_id=dataset_id,
                name=item.get("id", f"faq_{count+1}"),
                content=text,
                metadata={"id": item.get("id"), "category": item.get("category")},
            )
        count += 1
    return count


def ingest_products(client: DifyClient, dataset_id: str, jsonl_path: Path, forbidden: list[str], dry_run: bool) -> int:
    """v3 新規：化粧品商品データ。画像パス・成分・対応肌悩みをメタデータ化。"""
    count = 0
    for item in load_jsonl(jsonl_path):
        # 検索対象テキストは name + category + ingredients + skin_concerns + description
        text_parts = [
            f"商品名: {item.get('name', '')}",
            f"カテゴリ: {item.get('category', '')}",
            f"主要成分: {', '.join(item.get('ingredients', []))}",
            f"対応肌悩み: {', '.join(item.get('skin_concerns', []))}",
            f"説明: {item.get('description', '')}",
            f"価格: ¥{item.get('price_jpy', 0)} ({item.get('volume_ml', 0)}ml)",
        ]
        text = "\n".join(text_parts)

        hits = check_compliance(text, forbidden)
        if hits:
            print(f"  ⚠️ NG ワード検出（product={item.get('product_id')}）: {hits} → スキップ", file=sys.stderr)
            continue
        if dry_run:
            print(f"  [dry-run] {item.get('product_id')}: {item.get('name')}")
        else:
            client.add_document(
                dataset_id=dataset_id,
                name=item.get("product_id", f"product_{count+1}"),
                content=text,
                metadata={
                    "product_id": item.get("product_id"),
                    "category": item.get("category"),
                    "ingredients": item.get("ingredients", []),
                    "skin_concerns": item.get("skin_concerns", []),
                    "image_path": item.get("image_path", ""),
                    "price_jpy": item.get("price_jpy"),
                },
            )
        count += 1
    return count


def ingest_skin_concerns(client: DifyClient, dataset_id: str, jsonl_path: Path, forbidden: list[str], dry_run: bool) -> int:
    """v3 新規：肌悩み 5 軸 × 推奨成分・アドバイスのマッピング。"""
    count = 0
    for item in load_jsonl(jsonl_path):
        text_parts = [
            f"肌悩み: {item.get('concern', '')}",
            f"よくある相談: {item.get('user_message', '')}",
            f"推奨成分: {', '.join(item.get('recommended_ingredients', []))}",
            f"アドバイス: {item.get('advice', '')}",
        ]
        text = "\n".join(text_parts)

        hits = check_compliance(text, forbidden)
        if hits:
            print(f"  ⚠️ NG ワード検出（skin_id={item.get('id')}）: {hits} → スキップ", file=sys.stderr)
            continue
        if dry_run:
            print(f"  [dry-run] {item.get('id')}: {item.get('concern')} - {item.get('user_message', '')[:30]}...")
        else:
            client.add_document(
                dataset_id=dataset_id,
                name=item.get("id", f"skin_{count+1}"),
                content=text,
                metadata={
                    "id": item.get("id"),
                    "concern": item.get("concern"),
                    "recommended_ingredients": item.get("recommended_ingredients", []),
                },
            )
        count += 1
    return count


def ingest_policies(client: DifyClient, dataset_id: str, dir_path: Path, forbidden: list[str], dry_run: bool) -> int:
    count = 0
    for filename, content in load_markdown_files(dir_path):
        hits = check_compliance(content, forbidden)
        if hits:
            print(f"  ⚠️ NG ワード検出（{filename}）: {hits} → スキップ", file=sys.stderr)
            continue
        if dry_run:
            print(f"  [dry-run] {filename}: {len(content)} 文字")
        else:
            client.add_document(
                dataset_id=dataset_id,
                name=filename,
                content=content,
                metadata={"filename": filename},
            )
        count += 1
    return count


# ============================================================
# Main
# ============================================================

def main() -> int:
    parser = argparse.ArgumentParser(description="Dify Knowledge に 化粧品 EC データを投入")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--dry-run", action="store_true", help="投入せず内容だけ表示")
    parser.add_argument("--reset", action="store_true", help="既存の同名 Knowledge を削除してから作成")
    args = parser.parse_args()

    if not args.config.exists():
        sys.exit(f"❌ 設定ファイルが見つかりません: {args.config}")

    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    forbidden = config.get("competitive_compliance", {}).get("forbidden_keywords", [])

    base_url = os.getenv("DIFY_BASE_URL", "http://localhost/api")
    api_key = os.getenv("DIFY_API_KEY")
    if not api_key and not args.dry_run:
        sys.exit("❌ DIFY_API_KEY 環境変数が必要です（dry-run なら不要）。.env に設定してください。")

    client = DifyClient(base_url=base_url, api_key=api_key or "dummy")

    # 既存 Knowledge の確認 + reset
    if args.reset and not args.dry_run:
        print("[reset] 既存 Knowledge base を確認中...")
        for kb in client.list_knowledge():
            if kb["name"].startswith("Sample Beauty "):
                print(f"  削除: {kb['name']} (id={kb['id']})")
                client.delete_knowledge(kb["id"])

    # 4 Knowledge base を作成 + データ投入
    print()
    total = 0
    for kb_config in config["knowledge_bases"]:
        kb_id = kb_config["id"]
        kb_name = kb_config["name"]
        kb_desc = kb_config["description"]
        source = REPO_ROOT / kb_config["source"]

        print(f"[{kb_id}] Knowledge base '{kb_name}' 作成中...")
        if args.dry_run:
            print(f"  [dry-run] 作成スキップ")
            dataset_id = f"dryrun-{kb_id}"
        else:
            dataset = client.create_knowledge(name=kb_name, description=kb_desc)
            dataset_id = dataset["id"]
            print(f"  作成完了 (id={dataset_id})")

        # データ投入
        print(f"[{kb_id}] データ投入中: {source}")
        if not source.exists():
            print(f"  ⚠️ ソース不在: {source}（先に scripts/generate_sample_data.py を実行してください）")
            continue

        # Knowledge id ごとに対応する投入関数を呼ぶ
        if kb_id == "faq":
            n = ingest_faqs(client, dataset_id, source, forbidden, args.dry_run)
        elif kb_id == "products":
            n = ingest_products(client, dataset_id, source, forbidden, args.dry_run)
        elif kb_id == "skin_concerns":
            n = ingest_skin_concerns(client, dataset_id, source, forbidden, args.dry_run)
        elif kb_id == "policies":
            n = ingest_policies(client, dataset_id, source, forbidden, args.dry_run)
        else:
            print(f"  ⚠️ 未知の Knowledge id: {kb_id}", file=sys.stderr)
            continue

        print(f"  投入完了: {n} 件")
        total += n
        print()

    print(f"✅ 全体: {total} 件投入完了" + ("（dry-run）" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
