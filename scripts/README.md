# Scripts

カスタマーサポート RAG テンプレの運用スクリプト群。

## 含まれるスクリプト

### `generate_sample_data.py`

架空サンプルデータを生成。

```bash
python scripts/generate_sample_data.py \
  --faq-count 100 \
  --order-count 1000 \
  --lang ja
```

出力：
- `data/sample_faqs.jsonl`
- `data/sample_orders.jsonl`
- `data/sample_policies/*.md`

依存：`faker`、`anthropic`（FAQ 文章生成に Claude API 使用）

---

### `ingest.py`

サンプルデータを Dify Knowledge に一括投入。

```bash
python scripts/ingest.py
```

処理：
1. Dify API でログイン
2. Knowledge base 作成（FAQ / Orders / Policies）
3. データチャンク化（`dify/knowledge_config.yml` の設定使用）
4. Embedding 計算 → Weaviate に登録
5. 完了まで進捗表示

依存：`requests`、`PyYAML`

---

### `evaluate.py`

50 テストケースで応答品質を評価。

```bash
python scripts/evaluate.py --test-cases evaluation/test_cases.yaml
```

処理：
1. `test_cases.yaml` を読み込み
2. 各ケースを Dify API に投げて応答取得
3. 5 軸ルーブリック（正確性 50 / 網羅性 20 / トーン 10 / 応答時間 10 / コスト 10）で採点
   - 正確性・網羅性・トーン：Claude（Opus 4.5）で LLM-as-judge
   - 応答時間・コスト：実測
4. 結果を `evaluation/results/YYYY-MM-DD.json` に保存

依存：`promptfoo`、`anthropic`

---

### `benchmark.py`

性能ベンチマーク（latency / cost / throughput）。

```bash
python scripts/benchmark.py --output evaluation/results/benchmark_YYYY-MM-DD.json
```

処理：
1. ウォームアップ（10リクエスト）
2. 本計測（100リクエスト、並列度 1 / 5 / 10）
3. レイテンシ統計（p50 / p95 / p99）
4. コスト計算（Anthropic API usage ベース）
5. 結果保存
