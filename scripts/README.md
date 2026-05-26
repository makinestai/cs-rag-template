# スクリプト一覧

このフォルダには、テンプレートを動かすための補助スクリプトが入っています（v2.9.3、美容業界に特化した改訂版）。

## 含まれるスクリプト

### `generate_sample_data.py`（サンプルデータの生成）

架空のデータ（FAQ / 商品 / 肌悩み / ポリシー）を自動で作るスクリプトです。

```bash
# Claude API を使って文章生成
python scripts/generate_sample_data.py \
  --faq-count 30 \
  --product-count 30 \
  --lang ja

# Claude API を使わない（テンプレートだけで生成、コスト ¥0）
python scripts/generate_sample_data.py --no-claude
```

**生成されるもの：**

- `data/sample_faqs.jsonl`（FAQ データ）
- `data/sample_products.jsonl`（商品データ。v2.9.3 から、商品画像 URL・購入リンク・サイト限定特典・「同成分の高価格帯ライン」情報も付与）
- `data/sample_skin_concerns.jsonl`（6 軸の肌悩みデータ）
- `data/sample_policies/*.md`（配送・返品・プライバシーのポリシー文書）

**必要なライブラリ：** `faker`、`anthropic`（FAQ 文章生成に Claude API を使う場合のみ、`--no-claude` で省略可）

---

### `ingest.py`（サンプルデータを Dify に投入）

生成済みのサンプルデータを、Dify の知識ベースに一括登録します。

```bash
python scripts/ingest.py
```

**処理の流れ：**

1. Dify の API にログイン
2. 知識ベースを作成（FAQ / 商品 / 肌悩み / ポリシーの 4 種類）
3. データを適切なサイズに分割（設定は `dify/knowledge_config.yml`）
4. 各データを数値化（埋め込みベクトル）して Weaviate に保存
5. 完了するまで進捗を表示
6. 競業避止チェック（自動車・モビリティ・ロボティクスといった禁止語が含まれていないか確認）

**必要なライブラリ：** `requests`、`PyYAML`

---

### `evaluate.py`（品質評価）

**20 件のテストケース** で、応答の品質を 100 点満点で採点するスクリプトです（v2.9.3）。

```bash
# 20 件すべて評価（A 段階、約 ¥80〜100）
python scripts/evaluate.py --mode direct --limit 20 \
  --output evaluation/results/baseline_2026-05.json

# 5 件だけサクッと確認（スモークテスト、約 ¥15）
python scripts/evaluate.py --mode direct --smoke

# B 段階（Dify ワークフロー経由でサブセット評価、約 ¥30）
python scripts/evaluate.py --mode dify --limit 5

# カテゴリを絞って評価
python scripts/evaluate.py --mode direct --category skin_consultation
```

**処理の流れ：**

1. `evaluation/test_cases.yaml` を読み込む
2. 各ケースを実行
   - **A 段階（`--mode direct`）**：`experiments/minimal_multimodal.py` を関数として直接呼ぶ
   - **B 段階（`--mode dify`）**：Dify の chat-messages API に POST する
3. 5 つの観点で採点（正確性 50 / 網羅性 20 / トーン 10 / 応答時間 10 / コスト 10）
   - 正確性・網羅性・トーンは **採点役の AI（Claude Sonnet 4.5）が判定**（Claude の再利用機能を有効化）
   - 応答時間・コストは実測値
4. 競業避止チェック（応答に「自動車 / モビリティ / ロボティクス」などが含まれていたら全体 0 点）
5. 結果を `evaluation/results/YYYY-MM-DD.json` に保存（メタデータ + 各ケースの詳細 + 集計）

**必要なライブラリ：** `anthropic`、`python-dotenv`、`PyYAML`

**実装方式：** 自前 Python（pytest 風、Anthropic の SDK を直接呼ぶ）。Claude の **再利用機能（Prompt Caching）** を `cache_control: ephemeral` で細かく制御しています。

---

### `check_regression.py`（品質の劣化チェック、CI で使用）

公式ベースラインと、今回の評価結果を比較して、品質が下がっていないかチェックします。

```bash
python scripts/check_regression.py \
  --baseline evaluation/results/baseline_2026-05.json \
  --current /tmp/current.json \
  --warn-threshold -5 \
  --fail-threshold -15
```

平均点（`total_score_mean`）を比較し、`-5%` で警告（warn）、`-15%` でテスト失敗（exit 1）。

---

## 削除されたスクリプト

### ~~`benchmark.py`~~（v2.8 で省略を決定）

旧仕様にあった性能ベンチマーク用スクリプトです。`minimal_multimodal.py` の実行時にトークン使用量を表示する機能で代替できるため、削除しました。詳細は [`../../oss_b_review.md`](../../oss_b_review.md) の §4.5 を参照してください。
