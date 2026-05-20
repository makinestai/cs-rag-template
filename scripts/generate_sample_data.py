#!/usr/bin/env python3
"""
generate_sample_data.py — 架空サンプルデータ生成スクリプト

Customer Support RAG Template 用の動作確認データを Faker + Claude API で生成。

⚠️ 重要な原則：
- すべて Faker / Claude 生成の架空データ
- 個人情報・実在企業情報ゼロ
- 架空 EC「Sample Shop」設定（化粧品・食品・雑貨系、軽量商品中心）

使い方:
    # Claude API 利用版（多様性あり、API コスト ¥30-50）
    python scripts/generate_sample_data.py --faq-count 100 --order-count 1000

    # テンプレベース版（Claude API 不使用、API コスト ¥0）
    python scripts/generate_sample_data.py --no-claude --faq-count 30 --order-count 100

    # ドライラン（5 件のみ、動作確認用）
    python scripts/generate_sample_data.py --dry-run

依存:
    pip install faker python-dotenv
    pip install anthropic   # --no-claude を使わない場合のみ必要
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
    from dotenv import load_dotenv
    load_dotenv(override=True)
except ImportError:
    pass

# ============================================================
# 定数
# ============================================================

SHOP_NAME = "Sample Shop"
PRODUCT_CATEGORIES = [
    # 化粧品系
    "スキンケア", "メイクアップ", "フレグランス", "ヘアケア", "ボディケア",
    # 食品系
    "コーヒー豆", "紅茶", "オリーブオイル", "ジャム", "焼き菓子",
    # 雑貨系（軽量商品）
    "キャンドル", "アロマディフューザー", "ステーショナリー", "タオル", "食器",
]

FAQ_CATEGORIES = {
    "shipping": 30,
    "returns": 20,
    "products": 30,
    "account": 20,
}

ORDER_STATUSES = ["pending", "confirmed", "shipped", "delivered", "cancelled"]


# ============================================================
# FAQ テンプレート（--no-claude 用、API コスト ¥0）
# ============================================================

FAQ_TEMPLATES: dict[str, list[tuple[str, str]]] = {
    "shipping": [
        ("配送にかかる日数は？", "通常 3-5 営業日でお届けします。地域や時期により前後する場合があります。"),
        ("送料はいくらですか？", "全国一律 ¥500（税込）です。¥5,000 以上のご注文で送料無料。"),
        ("配送先を変更できますか？", "発送前であればマイページから変更可能です。発送後は配送業者に直接ご連絡ください。"),
        ("配送業者を指定できますか？", "現状、配送業者の指定はできません。ヤマト運輸または佐川急便での発送となります。"),
        ("不在の場合はどうなりますか？", "不在票が投函されます。再配達のご依頼は配送業者にお願いいたします。"),
        ("配送状況を追跡できますか？", "発送完了メールに記載された追跡番号で、配送業者サイトから確認可能です。"),
        ("海外発送はできますか？", "現状、海外発送には対応していません。国内のみの発送です。"),
        ("配達時間帯を指定できますか？", "ご注文時に午前 / 午後 / 夜間の 3 区分から指定可能です。"),
        ("土日祝に発送されますか？", "土日祝は発送業務をお休みしています。翌営業日の発送となります。"),
        ("注文後どのくらいで発送されますか？", "通常、ご注文確定後 1-2 営業日で発送いたします。"),
    ],
    "returns": [
        ("返品の手続きは？", "商品到着後 14日以内であればマイページから返品申請可能です。"),
        ("未開封なら全額返金されますか？", "未開封・未使用に限り商品代金を全額返金いたします。"),
        ("返送料は誰が負担しますか？", "お客様都合の返品の場合、お客様にご負担いただきます。"),
        ("返金はいつ振り込まれますか？", "返品申請後 7-10 営業日で指定口座に振込されます。"),
        ("交換は可能ですか？", "サイズや色違いの交換は可能です。マイページの返品申請から交換をご選択ください。"),
        ("不良品が届いた場合は？", "当社負担で返品・交換対応いたします。サポート窓口にご連絡ください。"),
        ("セール品は返品できますか？", "セール品は返品対象外となります。商品ページの注意書きをご確認ください。"),
    ],
    "products": [
        ("商品の保証期間は？", "全商品 1年間のメーカー保証付きです。保証書は商品同梱の封筒内です。"),
        ("成分表示はどこで確認できますか？", "商品ページの「商品仕様」セクションに記載しています。"),
        ("アレルギー情報はありますか？", "商品ページの「アレルゲン表示」をご確認ください。"),
        ("賞味期限はどのくらいですか？", "食品系商品は製造から 6 ヶ月-1 年です。商品ページに記載があります。"),
        ("ラッピング対応はありますか？", "¥300（税込）で有料ラッピング対応可能です。注文時にご選択ください。"),
        ("オーガニック認証はありますか？", "オーガニック商品には認証マークを商品ページに表示しています。"),
        ("使用方法を教えてください", "商品同梱の説明書、または商品ページの「使い方」セクションをご確認ください。"),
        ("再入荷の予定はありますか？", "再入荷時にお知らせを希望される場合は、商品ページの「再入荷通知」をご登録ください。"),
        ("セット販売はありますか？", "一部商品でセット販売を行っております。商品カテゴリの「セット・ギフト」をご覧ください。"),
    ],
    "account": [
        ("ログインできない場合は？", "パスワードリセット画面からメールアドレスを入力し、再設定してください。"),
        ("支払方法を変更できますか？", "マイページの「お支払い設定」から変更可能です。"),
        ("退会したい場合は？", "マイページの「アカウント設定」から退会手続きが可能です。"),
        ("メールアドレスを変更したい", "マイページの「会員情報」から変更可能です。確認メールが届きます。"),
        ("ポイントの有効期限は？", "獲得から 1 年間です。マイページで残高・有効期限を確認できます。"),
        ("クーポンはどこで使えますか？", "商品購入時のお支払い画面でクーポンコードを入力してください。"),
        ("領収書は発行できますか？", "マイページの注文詳細から PDF 領収書をダウンロード可能です。"),
    ],
}

POLICY_TEMPLATES: dict[str, str] = {
    "shipping": """# 配送ポリシー

## 配送日数
通常 3-5 営業日でお届けします。北海道・沖縄・離島は 5-7 営業日です。
土日祝日を挟む場合は前後します。

## 送料
全国一律 ¥500（税込）。¥5,000 以上のご注文で送料無料。

## 配送業者
ヤマト運輸または佐川急便を利用しています。配送業者の指定はできません。

## 配達時間帯
午前 / 午後 / 夜間の 3 区分から指定可能です。

## お問い合わせ
配送に関するお問い合わせは support@sample-shop.example.com まで。
""",
    "returns": """# 返品・交換ポリシー

## 返品期間
商品到着後 14日以内。

## 返金対応
未開封・未使用の商品に限り、商品代金を全額返金いたします。
返金は返品申請後 7-10 営業日で指定口座に振込いたします。

## 送料負担
お客様都合の返品は、返送料をお客様にご負担いただきます。
当社の不備（誤配送、不良品等）による返品は当社負担。

## 対象外
セール品、福袋、消費期限の短い食品は返品対象外となります。

## お問い合わせ
返品に関するお問い合わせは support@sample-shop.example.com まで。
""",
    "privacy": """# プライバシーポリシー抜粋

## 取得する情報
- 氏名、メールアドレス、配送先住所、電話番号
- 注文履歴、購入商品

## 利用目的
- 注文処理、配送、カスタマーサポート
- アカウント管理、不正利用防止

## 第三者提供
お客様の同意なく第三者に提供することはありません。
配送業者・決済代行業者には業務委託として最小限の情報を提供します。

## 保存期間
退会後 1 年間で個人情報は削除されます。法令に基づく保管が必要な情報は除きます。

## お問い合わせ
プライバシーに関するお問い合わせは privacy@sample-shop.example.com まで。
""",
}


# ============================================================
# FAQ 生成（Claude API 利用版）
# ============================================================

def generate_faqs_with_claude(count: int, lang: str = "ja") -> list[dict]:
    try:
        from anthropic import Anthropic
    except ImportError:
        sys.exit("--no-claude を使うか、anthropic を入れてください: pip install anthropic")

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key or api_key.startswith("sk-ant-api03-xxx"):
        sys.exit("❌ ANTHROPIC_API_KEY が必要です（または --no-claude オプション）")

    client = Anthropic(api_key=api_key)
    all_faqs: list[dict] = []
    for category, num in FAQ_CATEGORIES.items():
        adjusted = max(1, int(num * count / 100))
        prompt = _build_faq_prompt(category, adjusted, lang)
        response = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
        items = _parse_faq_response(response.content[0].text)
        for item in items:
            item["id"] = f"faq_{len(all_faqs) + 1:03d}"
            item["category"] = category
            all_faqs.append(item)
    return all_faqs[:count]


def _build_faq_prompt(category: str, count: int, lang: str) -> str:
    category_jp = {
        "shipping": "配送関連",
        "returns": "返品・交換",
        "products": "商品仕様",
        "account": "アカウント・支払い",
    }[category]
    return f"""\
架空 EC「Sample Shop」（化粧品・食品・雑貨を扱う軽量商品中心）の
カスタマーサポート FAQ を {count} 件、{category_jp} カテゴリで生成してください。

出力形式（JSON 配列、各要素は {{"question": "...", "answer": "..."}}）：
質問は実際の顧客が問い合わせそうな表現で、回答は 100-300 字程度。
言語：{'日本語' if lang == 'ja' else 'English'}

JSON 配列のみを出力（前後の説明文不要）。
"""


def _parse_faq_response(text: str) -> list[dict]:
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
# FAQ 生成（テンプレベース、--no-claude 用、API コスト ¥0）
# ============================================================

def generate_faqs_template(count: int, lang: str = "ja") -> list[dict]:
    """Claude API 不使用、FAQ_TEMPLATES から比率に従ってサンプリング。"""
    all_faqs: list[dict] = []
    for category, ratio_pct in FAQ_CATEGORIES.items():
        adjusted = max(1, int(count * ratio_pct / 100))
        templates = FAQ_TEMPLATES[category]
        for _ in range(adjusted):
            q, a = random.choice(templates)
            all_faqs.append({
                "id": f"faq_{len(all_faqs) + 1:03d}",
                "category": category,
                "question": q,
                "answer": a,
            })
    return all_faqs[:count]


# ============================================================
# Orders 生成（Faker のみ、Claude API 不使用）
# ============================================================

def generate_orders(faker: Faker, count: int) -> Iterable[dict]:
    base_date = datetime(2026, 1, 1)
    for i in range(1, count + 1):
        ordered_at = base_date + timedelta(days=random.randint(0, 150))
        status = random.choices(ORDER_STATUSES, weights=[5, 15, 20, 55, 5], k=1)[0]

        order: dict = {
            "order_id": f"ORD-{i:06d}",
            "customer_id": f"CUST-{random.randint(1, 200):03d}",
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

def generate_policies_with_claude(output_dir: Path, lang: str = "ja") -> list[str]:
    try:
        from anthropic import Anthropic
    except ImportError:
        sys.exit("--no-claude を使うか、anthropic を入れてください: pip install anthropic")

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key or api_key.startswith("sk-ant-api03-xxx"):
        sys.exit("❌ ANTHROPIC_API_KEY が必要です（または --no-claude）")

    client = Anthropic(api_key=api_key)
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
架空 EC「Sample Shop」（軽量商品中心）の {title} を Markdown 形式で生成してください。
- 実在カテゴリ・実在企業に関連する語彙は一切含まない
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


def generate_policies_template(output_dir: Path) -> list[str]:
    """テンプレベースのポリシー文書（Claude 不使用、API コスト ¥0）"""
    written: list[str] = []
    policies_dir = output_dir / "sample_policies"
    policies_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in POLICY_TEMPLATES.items():
        path = policies_dir / f"{filename}.md"
        path.write_text(content, encoding="utf-8")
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
    parser.add_argument("--dry-run", action="store_true", help="5 件のみ生成して動作確認")
    parser.add_argument("--no-claude", action="store_true",
                        help="Claude API 不使用（テンプレベース、API コスト ¥0）")
    args = parser.parse_args()

    if args.dry_run:
        args.faq_count = 5
        args.order_count = 5

    faker = Faker("ja_JP" if args.lang == "ja" else "en_US")
    Faker.seed(42)
    random.seed(42)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # FAQ
    if args.no_claude:
        print(f"[1/3] FAQ {args.faq_count} 件生成中（テンプレベース、API コスト ¥0）...")
        faqs = generate_faqs_template(args.faq_count, args.lang)
    else:
        print(f"[1/3] FAQ {args.faq_count} 件生成中（Claude Haiku 4.5）...")
        faqs = generate_faqs_with_claude(args.faq_count, args.lang)
    faq_path = args.output_dir / "sample_faqs.jsonl"
    with faq_path.open("w", encoding="utf-8") as f:
        for item in faqs:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"  → {faq_path}（{len(faqs)} 件）")

    # Orders（常に Faker のみ、Claude 不要）
    print(f"[2/3] Orders {args.order_count} 件生成中（Faker のみ）...")
    orders_path = args.output_dir / "sample_orders.jsonl"
    with orders_path.open("w", encoding="utf-8") as f:
        for order in generate_orders(faker, args.order_count):
            f.write(json.dumps(order, ensure_ascii=False) + "\n")
    print(f"  → {orders_path}（{args.order_count} 件）")

    # Policies
    if args.no_claude:
        print("[3/3] Policies 3 件生成中（テンプレベース、API コスト ¥0）...")
        paths = generate_policies_template(args.output_dir)
    else:
        print("[3/3] Policies 3 件生成中（Claude Haiku 4.5）...")
        paths = generate_policies_with_claude(args.output_dir, args.lang)
    for p in paths:
        print(f"  → {p}")

    print()
    if args.no_claude:
        print("✅ サンプルデータ生成完了（API コスト ¥0、テンプレベース）")
        print("  次のステップ: より自然な FAQ が必要なら --no-claude を外して再実行")
    else:
        print("✅ サンプルデータ生成完了")
    print("  次のステップ: make ingest で Dify Knowledge に投入")
    return 0


if __name__ == "__main__":
    sys.exit(main())
