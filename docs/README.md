# Documentation

カスタマーサポート RAG テンプレの詳細ドキュメント。

## ファイル

### `architecture.md`

システム構成図（Mermaid）。

- 全体構成（ユーザー → nginx → Dify → Knowledge / Claude API）
- データフロー
- コンポーネント責務
- 依存外部サービス

### `deployment.md`

本番デプロイ手順。

- ローカル開発（Mac + colima）
- AWS（EC2 / ECS）
- GCP（Compute Engine / Cloud Run）
- オンプレ Linux サーバ

### `customization.md`

自社データへの適用方法。

- ステップ1：FAQ データの置き換え
- ステップ2：注文データの構造変換
- ステップ3：ポリシー文書の置き換え
- ステップ4：ワークフローのカスタマイズ（業界別調整）

### `benchmarks.md`

性能ベンチマーク詳細。

- ベースライン結果（Claude Sonnet 4.5、サンプルデータ）
- モデル別比較（Haiku 4.5 / Sonnet 4.5 / Opus 4.5）
- スケール試験（同時接続数 1 / 5 / 10 / 50）
- コスト詳細（入力/出力トークン内訳、Prompt Caching 効果）

### `industry-cases.md`

業界別応用事例。

- E-commerce カスタマーサポート（このテンプレそのもの）
- 保険業界 Q&A（ポリシー文書を保険約款に置換）
- 社内 IT ヘルプデスク（FAQ を社内 FAQ に置換）
- 法務文書照会（注文 DB を契約書 DB に置換）

---

## 想定読者別の読む順序

### 「とりあえず動かしたい」エンジニア
1. リポジトリ Root の `README.md`
2. `customization.md`（自社データ置換）

### 「本番に導入を検討」情シス担当
1. リポジトリ Root の `README.md`
2. `architecture.md`（構成理解）
3. `deployment.md`（インフラ計画）
4. `benchmarks.md`（性能 / コスト把握）

### 「業界応用したい」経営層・PM
1. リポジトリ Root の `README.md`（特に Industry Use Cases）
2. `industry-cases.md`（事例）
3. AIOps Studio へ問い合わせ
