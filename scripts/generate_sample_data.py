#!/usr/bin/env python3
"""
generate_sample_data.py — 架空サンプルデータ生成スクリプト

Customer Support RAG Template 用の動作確認データを Faker + Claude API で生成。

⚠️ 重要な原則：
- すべて Faker / Claude 生成の架空データ
- 個人情報・実在企業情報ゼロ
- 架空 EC「Sample Shop」設定（化粧品・食品系、自動車/モビリティ系除外）

使い方:
    python scripts/generate_sample_data.py \
        --faq-count 100 \
        --order-count 1000 \
        --lang ja \
        --output-dir data

依存:
    pip install faker anthropic python-dotenv

このファイルは Day 8 ドラフト雛形。Day 8-9 で本実装完成。
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable

try:
    from faker import Faker
except ImportError:
    sys.exit("faker が必要です: pip install faker")

try:
    from anthropic import Anthropic
except ImportError:
    sys.exit("anthropic が必要です: pip install anthropic")

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # .env がなくても環境変数から取得試行

# ============================================================
# 定数
# ============================================================

# 架空 EC「Sample Shop」設定
SHOP_NAME = "Sample Shop"
PRODUCT_CATEGORIES = [
    # 化粧品系
    "スキンケア", "メイクアップ", "フレグランス", "ヘアケア", "ボディケア",
    # 食品系
    "コーヒー豆", "紅茶", "オリーブオイル", "ジャム", "焼き菓子",
    # 雑貨系（自動車・モビリティ NG）
    "キャンドル", "アロマディフューザー", "ステーショナリー", "タオル", "食器",
]

FAQ_CATEGORIES = {
    "shipping": 30,    # 配送関連
    "returns": 20,     # 返品・交換
    "products": 30,    # 商品仕様
    "account": 20,     # アカウント・支払い
}

ORDER_STATUSES = ["pending", "confirmed", "shipped", "delivered", "cancelled"]


# ============================================================
# FAQ 生成
# ============================================================

def generate_faqs(client: Anthropic, count: int, lang: str = "ja") -> list[dict]:
    """Claude API で FAQ を生成。

    各カテゴリ毎に指定件数を生成し、id を付与して返す。
    """
    all_faqs: list[dict] = []
    for category, num in FAQ_CATEGORIES.items():
        adjusted = int(num * count / 100)  # count に応じて比率調整
        prompt = _build_faq_prompt(category, adjusted, lang)
        response = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
        items = _parse_faq_response(response.content[0].text)
        for i, item in enumerate(items):
            item["id"] = f"faq_{len(all_faqs) + i + 1:03d}"
            item["category"] = category
        all_faqs.extend(items)
    return all_faqs


def _build_faq_prompt(category: str, count: int, lang: str) -> str:
    category_jp = {
        "shipping": "配送関連",
        "returns": "返品・交換",
        "products": "商品仕様",
        "account": "アカウント・支払い",
    }[category]
    return f"""\
架空 EC「Sample Shop」（化粧品・食品・雑貨を扱う、自動車関連は扱わない）の
カスタマーサポート FAQ を {count} 件、{category_jp} カテゴリで生成してください。

出力形式（JSON 配列、各要素は {{"question": "...", "answer": "..."}}）：
質問は実際の顧客が問い合わせそうな表現で、回答は 100-300 字程度。
言語：{'日本語' if lang == 'ja' else 'English'}

JSON 配列のみを出力（前後の説明文不要）。
"""


def _parse_faq_response(text: str) -> list[dict]:
    # Claude が時々 markdown codeblock で囲むので除去
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1]) if lines[-1].startswith("```") else "\n".join(lines[1:])
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        print(f"⚠️ FAQ JSON 解析失敗: {e}", file=sys.stderr)
        return []


# ============================================================
# Orders 生成
# ============================================================

def generate_orders(faker: Faker, count: int) -> Iterable[dict]:
    """Faker で架空注文データを生成。顧客名・住所は仮名 ID のみ。"""
    base_date = datetime(2026, 1, 1)
    for i in range(1, count + 1):
        ordered_at = base_date + timedelta(days=random.randint(0, 150))
        status = random.choices(
            ORDER_STATUSES,
            weights=[5, 15, 20, 55, 5],  # delivered が多い
            k=1,
        )[0]

        order: dict = {
            "order_id": f"ORD-{i:06d}",
            "customer_id": f"CUST-{random.randint(1, 200):03d}",  # 仮名 ID のみ
            "product_id": f"PROD-{random.randint(1, 100):03d}",
            "product_category": random.choice(PRODUCT_CATEGORIES),
            "ordered_at": ordered_at.strftime("%Y-%m-%d"),
            "status": status,
            "amount": random.choice([980, 1980, 2980, 4980, 5980, 7980, 9800, 12800]),
        }

        if status in ("shipped", "delivered"):
            shipped_at = ordered_at + timedelta(days=1)
            order["shipped_at"] = shipped_at.strftime("%Y-%m-%d")
            order["tracking_number"] = f"TRK-{faker.bothify(text='??########').upper()}"

        if status == "delivered":
            delivered_at = ordered_at + timedelta(days=random.randint(2, 5))
            order["delivered_at"] = delivered_at.strftime("%Y-%m-%d")

        yield order


# ============================================================
# Policies 生成
# ============================================================

def generate_policies(client: Anthropic, output_dir: Path, lang: str = "ja") -> list[str]:
    """3 つのポリシー文書（配送 / 返品 / プライバシー）を Claude で生成。"""
    policies = {
        "shipping": "配送ポリシー",
        "returns": "返品・交換ポリシー",
        "privacy": "プライバシーポリシー抜粋",
    }
    written: list[str] = []
    policies_dir = output_dir / "sample_policies"
    policies_dir.mkdir(parents=True, exist_ok=True)

    for filename, title in policies.items():
        prompt = f"""\
架空 EC「Sample Shop」の {title} を Markdown 形式で生成してください。
- 自動車・モビリティ・自動運転・ロボティクス系は一切含まない
- 個人情報・実在企業情報ゼロ
- 500-1000 字程度、見出し（## / ###）構造あり
- 言語：{'日本語' if lang == 'ja' else 'English'}

Markdown のみ出力（前後の説明文不要）。
"""
        response = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        path = policies_dir / f"{filename}.md"
        path.write_text(text, encoding="utf-8")
        written.append(str(path))
    return written


# ============================================================
# Main
# ============================================================

def main() -> int:
    parser = argparse.ArgumentParser(description="架空サンプルデータ生成")
    parser.add_argument("--faq-count", type=int, default=100)
    parser.add_argument("--order-count", type=int, default=1000)
    parser.add_argument("--lang", choices=["ja", "en"], default="ja")
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    parser.add_argument("--dry-run", action="store_true", help="5件のみ生成して動作確認")
    args = parser.parse_args()

    if args.dry_run:
        args.faq_count = 5
        args.order_count = 5

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        sys.exit("ANTHROPIC_API_KEY 環境変数が必要です（.env に設定）")

    client = Anthropic(api_key=api_key)
    faker = Faker("ja_JP" if args.lang == "ja" else "en_US")
    Faker.seed(42)
    random.seed(42)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # FAQ
    print(f"[1/3] FAQ {args.faq_count} 件生成中...")
    faqs = generate_faqs(client, args.faq_count, args.lang)
    faq_path = args.output_dir / "sample_faqs.jsonl"
    with faq_path.open("w", encoding="utf-8") as f:
        for item in faqs:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"  → {faq_path}（{len(faqs)} 件）")

    # Orders
    print(f"[2/3] Orders {args.order_count} 件生成中...")
    orders_path = args.output_dir / "sample_orders.jsonl"
    with orders_path.open("w", encoding="utf-8") as f:
        for order in generate_orders(faker, args.order_count):
            f.write(json.dumps(order, ensure_ascii=False) + "\n")
    print(f"  → {orders_path}（{args.order_count} 件）")

    # Policies
    print(f"[3/3] Policies 3 件生成中...")
    paths = generate_policies(client, args.output_dir, args.lang)
    for p in paths:
        print(f"  → {p}")

    print()
    print("✅ サンプルデータ生成完了")
    print("  次のステップ: make ingest で Dify Knowledge に投入")
    return 0


if __name__ == "__main__":
    sys.exit(main())
