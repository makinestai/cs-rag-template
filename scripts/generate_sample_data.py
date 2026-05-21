#!/usr/bin/env python3
"""
generate_sample_data.py — 化粧品 EC + 肌悩み相談 サンプルデータ生成

Customer Support RAG Template（v3 美容業界集中版）用のサンプルデータを生成。
Faker + Claude Haiku 4.5（任意）で架空 EC「Sample Beauty Shop」のデータを作る。

⚠️ 重要な原則：
- 全データ架空（Faker / Claude 生成）、実在ブランド・個人情報ゼロ
- 薬機法配慮：効能効果断定なし、「個人差あり」「医師相談推奨」を必須
- 競業避止：軽量商品中心（化粧品・スキンケア）、自動車系語彙ゼロ

使い方:
    # Claude API 利用版（API コスト ¥30-80）
    python scripts/generate_sample_data.py --faq-count 50 --product-count 30

    # テンプレベース版（API コスト ¥0）
    python scripts/generate_sample_data.py --no-claude --faq-count 30 --product-count 20

    # ドライラン（5 件のみ）
    python scripts/generate_sample_data.py --dry-run

依存:
    pip install faker python-dotenv
    pip install anthropic   # --no-claude を使わない場合のみ
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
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
# 定数（化粧品 EC 用、軽量商品中心）
# ============================================================

SHOP_NAME = "Sample Beauty Shop"

# 商品カテゴリ（化粧品・スキンケア中心、自動車系完全除外）
PRODUCT_CATEGORIES = [
    "保湿クリーム", "美容液", "化粧水", "クレンジング", "洗顔",
    "美白セラム", "ニキビケア", "アンチエイジング", "アイクリーム", "リップケア",
    "サンスクリーン", "フェイスマスク", "BBクリーム", "ヘアセラム", "ボディローション",
]

# 肌悩み 5 軸（AI 肌診断対応）
SKIN_CONCERNS = ["ニキビ", "シミ", "赤み", "毛穴", "乾燥"]

# よくある成分（架空でも実在感のあるもの）
INGREDIENTS = [
    "ヒアルロン酸", "セラミド", "ビタミン C 誘導体", "ナイアシンアミド",
    "レチノール", "コラーゲン", "プラセンタ", "アルブチン", "トラネキサム酸",
    "コエンザイム Q10", "ペプチド", "グリチルリチン酸", "アラントイン", "サリチル酸",
]

FAQ_CATEGORIES = {
    "shipping": 20,
    "returns": 15,
    "products": 35,
    "skincare": 20,  # スキンケアの一般的な質問
    "account": 10,
}

ORDER_STATUSES = ["pending", "confirmed", "shipped", "delivered", "cancelled"]


# ============================================================
# FAQ テンプレート（--no-claude 用、薬機法配慮）
# ============================================================

FAQ_TEMPLATES: dict[str, list[tuple[str, str]]] = {
    "shipping": [
        ("配送にかかる日数は？", "通常 3-5 営業日でお届けします。地域により前後する場合があります。"),
        ("送料はいくらですか？", "全国一律 ¥500（税込）。¥5,000 以上のご注文で送料無料。"),
        ("不在の場合は再配達してもらえますか？", "不在票が投函されます。配送業者へ再配達をご依頼ください。"),
        ("ギフトラッピングはできますか？", "¥300（税込）で有料ラッピング対応可能です。注文時にご選択ください。"),
    ],
    "returns": [
        ("商品開封後の返品はできますか？", "肌に合わなかった場合に限り、開封後でも商品到着 14 日以内なら返品可能です（一部商品除く）。"),
        ("返金はいつ振り込まれますか？", "返品申請後 7-10 営業日で指定口座に振込されます。"),
        ("返送料は誰が負担しますか？", "お客様都合の返品はお客様負担、商品不良の場合は当社負担です。"),
    ],
    "products": [
        ("成分表示はどこで確認できますか？", "商品ページの「成分」セクションに全成分を表示しています。"),
        ("アレルギーがあります、使用できますか？", "個人差があるため、必ず成分表示をご確認ください。心配な場合は医師にご相談ください。"),
        ("オーガニック認証はありますか？", "認証取得商品には「ECOCERT」「COSMOS」マークを商品ページに表示しています。"),
        ("パッチテストは推奨されますか？", "新しい化粧品をお使いになる際は、目立たない部位でパッチテストを行うことをおすすめします。"),
        ("敏感肌でも使えますか？", "敏感肌向け商品をご用意しています。個人差があるため、まずは少量からお試しください。"),
        ("使用期限はどのくらいですか？", "未開封で製造から 3 年、開封後は 6 ヶ月以内のご使用をおすすめします。"),
        ("妊娠中でも使えますか？", "成分により異なります。レチノール等は避けるのが一般的です。医師にご相談ください。"),
        ("男性でも使えますか？", "男性のお客様にもご利用いただけます。性別問わず、肌悩みに合わせてお選びください。"),
    ],
    "skincare": [
        ("ニキビ跡はどうやってケアすればいいですか？", "保湿と紫外線対策が基本です。ビタミン C 誘導体配合のセラムをおすすめします。改善には個人差があります。"),
        ("シミができてしまいました、消せますか？", "美白成分（ナイアシンアミド、アルブチン等）配合の商品で予防・ケアできますが、改善には数ヶ月かかります。気になる場合は皮膚科医にご相談ください。"),
        ("毛穴が気になります", "クレンジング・洗顔で角質ケアを丁寧に。引き締め化粧水と組み合わせると効果的です。"),
        ("乾燥肌の対処法は？", "セラミド・ヒアルロン酸配合の保湿剤を朝晩使用。洗顔時はぬるま湯（32℃前後）を推奨します。"),
        ("赤みが出やすいです", "敏感肌向けのアラントイン・グリチルリチン酸配合商品をお試しください。改善しない場合は医師にご相談ください。"),
        ("スキンケアの正しい順番は？", "クレンジング → 洗顔 → 化粧水 → 美容液 → 乳液 → クリーム の順が一般的です。"),
    ],
    "account": [
        ("ログインできない場合は？", "パスワードリセット画面からメールアドレスを入力し再設定してください。"),
        ("ポイントの有効期限は？", "獲得から 1 年間です。マイページで残高をご確認いただけます。"),
        ("退会したい場合は？", "マイページの「アカウント設定」から退会手続き可能です。"),
    ],
}


# ============================================================
# 商品データ生成（v3 新規、Faker + テンプレ）
# ============================================================

def generate_products(count: int) -> Iterable[dict]:
    """架空化粧品商品データ。成分・効能（薬機法配慮表現）・価格・画像ファイル名。"""
    for i in range(1, count + 1):
        category = random.choice(PRODUCT_CATEGORIES)
        ingredients_used = random.sample(INGREDIENTS, k=random.randint(2, 4))
        skin_concerns_target = random.sample(SKIN_CONCERNS, k=random.randint(1, 3))

        yield {
            "product_id": f"PROD-{i:04d}",
            "name": f"Sample {category} #{i}",
            "category": category,
            "ingredients": ingredients_used,
            "skin_concerns": skin_concerns_target,
            # 効能効果断定 NG、「向け」「サポート」表現で薬機法配慮
            "description": f"{', '.join(skin_concerns_target)}が気になる方向けの{category}。"
                           f"{ingredients_used[0]}と{ingredients_used[1]}を配合し、毎日のスキンケアをサポートします。"
                           f"※効果には個人差があります。",
            "price_jpy": random.choice([1980, 2980, 3980, 4980, 5980, 7980, 9800]),
            "volume_ml": random.choice([30, 50, 100, 150, 200]),
            "image_path": f"data/sample_images/product_{i:04d}.jpg",
        }


# ============================================================
# 肌悩み相談データ生成（AI 肌診断との連動）
# ============================================================

SKIN_CONCERN_TEMPLATES: dict[str, list[dict]] = {
    "ニキビ": [
        {
            "concern": "ニキビ",
            "user_message": "顎にニキビができやすいです。どうしたら良いですか？",
            "recommended_ingredients": ["サリチル酸", "ナイアシンアミド", "グリチルリチン酸"],
            "advice": "皮脂分泌の多い部位は洗顔を丁寧に。サリチル酸配合のニキビケア商品をお試しください。"
                      "炎症が強い場合は皮膚科医にご相談ください。改善には個人差があります。",
        },
        {
            "concern": "ニキビ",
            "user_message": "ニキビ跡が消えません",
            "recommended_ingredients": ["ビタミン C 誘導体", "ナイアシンアミド", "レチノール"],
            "advice": "ビタミン C 誘導体配合のセラムで継続的なケアを。紫外線対策も重要です。"
                      "深い瘢痕は医療機関での治療が必要な場合があります。",
        },
    ],
    "シミ": [
        {
            "concern": "シミ",
            "user_message": "頬のシミが気になります",
            "recommended_ingredients": ["ナイアシンアミド", "アルブチン", "トラネキサム酸"],
            "advice": "美白成分配合の美容液で予防・ケアを。日焼け止めの併用が必須です。"
                      "改善には数ヶ月かかり、個人差があります。気になる場合は皮膚科医にご相談ください。",
        },
    ],
    "赤み": [
        {
            "concern": "赤み",
            "user_message": "肌が赤くなりやすく敏感です",
            "recommended_ingredients": ["アラントイン", "グリチルリチン酸", "セラミド"],
            "advice": "敏感肌向けの低刺激商品をお試しください。バリア機能をサポートするセラミド配合品が向いています。"
                      "持続的な赤みは皮膚科医に相談を。",
        },
    ],
    "毛穴": [
        {
            "concern": "毛穴",
            "user_message": "鼻の毛穴の黒ずみが気になります",
            "recommended_ingredients": ["サリチル酸", "ナイアシンアミド", "ビタミン C 誘導体"],
            "advice": "酵素洗顔や AHA・BHA 配合のクレンジングで角質ケア。強く擦らないことが大切です。",
        },
    ],
    "乾燥": [
        {
            "concern": "乾燥",
            "user_message": "冬になると肌がカサカサします",
            "recommended_ingredients": ["セラミド", "ヒアルロン酸", "コラーゲン"],
            "advice": "セラミド配合の保湿剤を朝晩使用。洗顔は熱すぎないお湯（32℃前後）で。",
        },
    ],
}


def generate_skin_concerns_data() -> Iterable[dict]:
    """肌悩み × 推奨商品マッピングを返す。"""
    idx = 1
    for concern, templates in SKIN_CONCERN_TEMPLATES.items():
        for tpl in templates:
            yield {
                "id": f"skin_{idx:03d}",
                **tpl,
            }
            idx += 1


# ============================================================
# FAQ 生成（Claude API 版）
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
        "products": "商品仕様・成分",
        "skincare": "スキンケア全般（肌悩み・使い方）",
        "account": "アカウント・支払い",
    }[category]
    return f"""\
架空 EC「Sample Beauty Shop」（化粧品・スキンケア専門）の
カスタマーサポート FAQ を {count} 件、{category_jp} カテゴリで生成してください。

【薬機法配慮の必須ルール】
- 効能効果断定（「治る」「治療する」「即効性あり」等）は NG
- 「個人差があります」「気になる場合は医師にご相談ください」等の配慮を含める
- 化粧品の範囲を超える表現（医薬品的効能）は使わない

出力形式（JSON 配列、各要素は {{"question": "...", "answer": "..."}}）：
質問は実際の顧客が問い合わせそうな表現、回答は 100-300 字。
言語：{'日本語' if lang == 'ja' else 'English'}

JSON 配列のみ出力（前後の説明文不要）。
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
# FAQ 生成（テンプレベース、--no-claude）
# ============================================================

def generate_faqs_template(count: int, lang: str = "ja") -> list[dict]:
    """テンプレからサンプリング、API ¥0。"""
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
# Policies 生成（化粧品 EC 向け）
# ============================================================

POLICY_TEMPLATES: dict[str, str] = {
    "shipping": """# 配送ポリシー

## 配送日数
通常 3-5 営業日でお届け。北海道・沖縄・離島は 5-7 営業日。

## 送料
全国一律 ¥500（税込）。¥5,000 以上で送料無料。

## お問い合わせ
配送に関するお問い合わせは support@sample-beauty.example.com まで。
""",
    "returns": """# 返品・交換ポリシー

## 返品期間
商品到着後 14 日以内。肌に合わなかった場合は開封後でも返品可能（一部商品除く）。

## 返金対応
返品申請後 7-10 営業日で指定口座に振込。

## 送料負担
お客様都合：お客様負担。商品不良・誤配送：当社負担。

## お問い合わせ
返品に関するお問い合わせは support@sample-beauty.example.com まで。
""",
    "privacy": """# プライバシーポリシー抜粋

## 取得する情報
- 氏名、メールアドレス、配送先住所、電話番号
- 注文履歴、購入商品、肌悩み相談履歴（任意）

## 肌画像の取扱い
AI 肌診断機能をご利用の際、肌画像は**お客様の端末内で処理**され、当社サーバーには保存されません。
画像から抽出された特徴量のみ、商品推奨の精度向上のために利用する場合があります（個人を特定する情報ではありません）。

## 利用目的
注文処理、配送、カスタマーサポート、商品推奨。

## 第三者提供
お客様の同意なく第三者に提供することはありません。

## お問い合わせ
プライバシーに関するお問い合わせは privacy@sample-beauty.example.com まで。
""",
}


def generate_policies_template(output_dir: Path) -> list[str]:
    written: list[str] = []
    policies_dir = output_dir / "sample_policies"
    policies_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in POLICY_TEMPLATES.items():
        path = policies_dir / f"{filename}.md"
        path.write_text(content, encoding="utf-8")
        written.append(str(path))
    return written


def generate_policies_with_claude(output_dir: Path, lang: str = "ja") -> list[str]:
    try:
        from anthropic import Anthropic
    except ImportError:
        sys.exit("--no-claude を使うか、anthropic を入れてください")

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key or api_key.startswith("sk-ant-api03-xxx"):
        sys.exit("❌ ANTHROPIC_API_KEY が必要です")

    client = Anthropic(api_key=api_key)
    policies = {
        "shipping": "配送ポリシー",
        "returns": "返品・交換ポリシー（肌に合わなかった場合の対応含む）",
        "privacy": "プライバシーポリシー（AI 肌診断の画像取扱い含む）",
    }
    written: list[str] = []
    policies_dir = output_dir / "sample_policies"
    policies_dir.mkdir(parents=True, exist_ok=True)
    for filename, title in policies.items():
        prompt = f"""\
架空 EC「Sample Beauty Shop」（化粧品・スキンケア専門）の {title} を Markdown 形式で生成。
- 個人情報・実在企業情報ゼロ
- 薬機法配慮（効能効果断定なし）
- 500-1000 字、見出し（## / ###）構造あり
- 言語：{'日本語' if lang == 'ja' else 'English'}

Markdown のみ出力。
"""
        response = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        path = policies_dir / f"{filename}.md"
        path.write_text(response.content[0].text.strip(), encoding="utf-8")
        written.append(str(path))
    return written


# ============================================================
# Main
# ============================================================

def main() -> int:
    parser = argparse.ArgumentParser(description="化粧品 EC 架空サンプルデータ生成")
    parser.add_argument("--faq-count", type=int, default=50)
    parser.add_argument("--product-count", type=int, default=30)
    parser.add_argument("--lang", choices=["ja", "en"], default="ja")
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    parser.add_argument("--dry-run", action="store_true", help="5 件のみ生成")
    parser.add_argument("--no-claude", action="store_true",
                        help="Claude API 不使用、テンプレベース、API ¥0")
    args = parser.parse_args()

    if args.dry_run:
        args.faq_count = 5
        args.product_count = 5

    Faker.seed(42)
    random.seed(42)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # 1. FAQ
    if args.no_claude:
        print(f"[1/4] FAQ {args.faq_count} 件生成（テンプレベース、API ¥0）...")
        faqs = generate_faqs_template(args.faq_count, args.lang)
    else:
        print(f"[1/4] FAQ {args.faq_count} 件生成（Claude Haiku 4.5）...")
        faqs = generate_faqs_with_claude(args.faq_count, args.lang)
    faq_path = args.output_dir / "sample_faqs.jsonl"
    with faq_path.open("w", encoding="utf-8") as f:
        for item in faqs:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"  → {faq_path}（{len(faqs)} 件）")

    # 2. Products
    print(f"[2/4] Products {args.product_count} 件生成（Faker + テンプレ）...")
    products_path = args.output_dir / "sample_products.jsonl"
    with products_path.open("w", encoding="utf-8") as f:
        for product in generate_products(args.product_count):
            f.write(json.dumps(product, ensure_ascii=False) + "\n")
    print(f"  → {products_path}（{args.product_count} 件）")

    # 3. Skin Concerns
    print("[3/4] Skin Concerns 生成（肌悩み 5 軸 × 推奨商品マッピング）...")
    concerns_path = args.output_dir / "sample_skin_concerns.jsonl"
    concerns_list = list(generate_skin_concerns_data())
    with concerns_path.open("w", encoding="utf-8") as f:
        for item in concerns_list:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"  → {concerns_path}（{len(concerns_list)} 件）")

    # 4. Policies
    if args.no_claude:
        print("[4/4] Policies 3 件生成（テンプレベース、API ¥0）...")
        paths = generate_policies_template(args.output_dir)
    else:
        print("[4/4] Policies 3 件生成（Claude Haiku 4.5）...")
        paths = generate_policies_with_claude(args.output_dir, args.lang)
    for p in paths:
        print(f"  → {p}")

    print()
    if args.no_claude:
        print("✅ サンプルデータ生成完了（API ¥0、テンプレベース）")
    else:
        print("✅ サンプルデータ生成完了")
    print("  次: make ingest で Dify Knowledge に投入")
    return 0


if __name__ == "__main__":
    sys.exit(main())
