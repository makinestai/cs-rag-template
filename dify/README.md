# Dify Workflow Definitions

このディレクトリには、カスタマーサポート RAG の Dify ワークフロー定義が含まれます。

## ファイル

### `workflow.yml`

Dify Web UI からインポート可能なワークフロー定義（YAML）。

**インポート手順：**
1. Dify Web UI（http://localhost）にログイン
2. Studio → 「DSLからインポート」
3. `workflow.yml` を選択
4. インポート完了 → 動作確認

**ワークフロー構成：**
- 入力：ユーザーの質問（テキスト）
- ステップ1：意図分類（FAQ / 注文照会 / ポリシー / 複合）
- ステップ2：必要な Knowledge 検索
  - FAQ Knowledge
  - Orders Knowledge
  - Policies Knowledge
- ステップ3：Claude（Sonnet 4.5）で応答生成
- 出力：応答文 + 引用元（出典表示）

### `knowledge_config.yml`

Dify Knowledge base の設定（チャンクサイズ、Embedding モデル等）。

`make ingest` 実行時にこの設定が適用される。

---

## モデル設定

デフォルト：**Claude Sonnet 4.5**（コスト・速度・品質のバランス）

別モデルに変更する場合：
- `workflow.yml` の `model_name` を変更
- 例：`claude-haiku-4-5`（より安く速い、軽い問い合わせ向け）
- 例：`claude-opus-4-5`（より高品質、複雑問い合わせ向け）

---

## 評価モード切り替え

`promptfoo` で評価する際は、`workflow.yml` の `temperature` を 0 にして決定的応答を取得することを推奨。

詳細：`../evaluation/README.md`
