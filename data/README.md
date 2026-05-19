# Sample Data

このディレクトリには、カスタマーサポート RAG の動作確認用 **架空サンプルデータ** が含まれます。

## ⚠️ 重要な原則

- **個人情報ゼロ**：すべて Faker で生成した仮名・架空データ
- **実在企業情報ゼロ**：架空 EC「Sample Shop」設定
- 本番運用時は **必ず自社データに置換**

---

## ファイル構成

### `sample_faqs.jsonl`（100件）

カテゴリ別 FAQ：

| カテゴリ | 件数 |
|---|---|
| 配送関連 | 30件 |
| 返品・交換 | 20件 |
| 商品仕様 | 30件 |
| アカウント・支払い | 20件 |

フォーマット：

```json
{"id": "faq_001", "category": "shipping", "question": "配送にかかる日数は？", "answer": "通常 3-5 営業日..."}
```

### `sample_orders.jsonl`（1,000件）

架空注文データ（Faker 生成）：

```json
{
  "order_id": "ORD-000001",
  "customer_id": "CUST-001",
  "product_id": "PROD-042",
  "ordered_at": "2026-04-01",
  "status": "delivered",
  "amount": 5980,
  "shipped_at": "2026-04-02",
  "delivered_at": "2026-04-04"
}
```

**注意**：customer_id は仮名 ID のみ。実顧客名・住所・電話番号は **一切含めず**。

### `sample_policies/`

架空 EC「Sample Shop」のポリシー文書：

- `shipping.md` — 配送ポリシー
- `returns.md` — 返品・交換ポリシー
- `privacy.md` — プライバシーポリシー抜粋

---

## サンプルデータ再生成

`make generate-data` または直接：

```bash
python scripts/generate_sample_data.py \
  --faq-count 100 \
  --order-count 1000 \
  --lang ja
```

オプション：
- `--faq-count`：FAQ 件数（デフォルト 100）
- `--order-count`：注文件数（デフォルト 1000）
- `--lang`：`ja` or `en`

---

## 自社データへの置換手順

詳細は `../docs/customization.md` 参照。

要約：
1. `sample_faqs.jsonl` を自社 FAQ に置換（同じ JSONL フォーマット）
2. `sample_orders.jsonl` を自社注文 DB から export
3. `sample_policies/` を自社ポリシー文書に置換
4. `make ingest` で Knowledge に再投入
