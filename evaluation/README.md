# Evaluation Harness

カスタマーサポート RAG の **品質を数値で測る** 評価基盤。

## なぜ評価が重要か

- 「動きました」では本番運用に持っていけない
- クライアントへの説得材料（数字で語る）
- リグレッション検知（モデル変更・プロンプト変更時）

## 5 軸ルーブリック（100点満点）

| 軸 | 配点 | 評価内容 | 評価方法 |
|---|---|---|---|
| **正確性** | 50 | 正しい情報を返したか | Claude (Opus 4.5) で LLM-as-judge |
| **網羅性** | 20 | 必要情報を網羅したか | 同上 |
| **トーン** | 10 | 接客品質として適切か | 同上 |
| **応答時間** | 10 | 3秒以内 10点 / 5秒以内 5点 / 10秒以内 2点 / それ以上 0点 | 実測 |
| **コスト効率** | 10 | 1リクエスト ¥10以内 10点 / ¥30以内 5点 / それ以上 0点 | 実測 |

---

## ファイル構成

### `test_cases.yaml`

50 テストケース（YAML 形式）。

```yaml
cases:
  - id: tc_001
    category: faq_simple
    question: "配送にかかる日数は？"
    expected_topics:
      - "配送日数"
      - "営業日"
      - "地域による差"
    expected_sources:
      - "faq_001"
      - "shipping.md"

  - id: tc_002
    category: order_lookup
    question: "注文 ORD-000123 の配送状況を教えて"
    expected_topics:
      - "配送ステータス"
      - "追跡情報"
    requires_order_data: true

  # ... 計 50ケース
```

### カテゴリ別件数

| カテゴリ | 件数 | 内容 |
|---|---|---|
| `faq_simple` | 20 | FAQ で即答可能な質問 |
| `order_lookup` | 15 | 注文情報を要する質問 |
| `policy_interpretation` | 10 | ポリシー解釈を要する質問 |
| `composite` | 5 | FAQ + 注文 + ポリシー の複合質問 |

### `rubrics.md`

採点基準の詳細説明。LLM-as-judge のプロンプトもここに記載。

### `results/`

評価結果（JSON）の保存先。

`baseline_2026-05.json` のみリポジトリにコミット（比較用ベースライン）。
それ以降の実行結果は `.gitignore` で除外。

---

## 実行方法

```bash
# 全テストケース実行
make evaluate

# または
python scripts/evaluate.py --test-cases evaluation/test_cases.yaml

# 特定カテゴリのみ
python scripts/evaluate.py --test-cases evaluation/test_cases.yaml --category order_lookup
```

---

## CI 連携

`.github/workflows/ci.yml` で：
- PR 時：5 ケースのスモークテスト
- main マージ時：50 ケース全件評価 + baseline との回帰チェック
