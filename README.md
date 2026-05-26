# Beauty AI Customer Support Template

> **化粧品 EC・美容医療クリニック・ヘルスケア D2C 向け、AI カスタマーサポートのテンプレート**
> Claude（Anthropic 社の AI、文章 + 画像の両方扱える）+ Dify（ノーコード AI 開発ツール）+ LangChain で構築。
> CVPR Workshop 2025（コンピュータビジョン国際会議）採択者が実装。
> Fork して `make up` するだけで、1 時間で動くデモが立ち上がります。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Dify](https://img.shields.io/badge/Dify-1.x-blue)](https://dify.ai/)
[![Claude](https://img.shields.io/badge/Claude-Sonnet_4.5_vision-purple)](https://claude.com/)
[![CI](https://github.com/makinestai/cs-rag-template/actions/workflows/ci.yml/badge.svg)](https://github.com/makinestai/cs-rag-template/actions)

---

## このテンプレートに含まれるもの

- ✅ **動く Dify ワークフロー**（インポート用の `.yml` 同梱、5 ステップで構成：質問の意図を判別 → 知識検索 3 種 + 肌画像の観察 → 薬機法に配慮した応答）
- ✅ **AI による肌の観察機能**（Claude Sonnet 4.5 の画像認識を使い、**6 つの観点**で評価：ニキビ / ニキビ跡 / シミ / 赤み / 毛穴 / 乾燥）
- ✅ **サンプルデータ**（架空の化粧品 FAQ 5 件 + 商品 5 件 + 肌悩み相談 6 件 + ポリシー 3 件。**個人情報ゼロ**、Faker ライブラリで自動生成）
- ✅ **データを一括で投入する仕組み**（`make ingest` で、サンプルデータを Dify の知識ベースに登録）
- ✅ **品質評価の仕組み**（自前の Python スクリプト + **20 件のテストケース**：FAQ 8 / 商品 5 / 肌診断 5 / 複合 2）+ Claude Sonnet 4.5 が採点役 + 再利用機能（Prompt Caching）でコスト削減
- ✅ **2 段階の評価**（A：プロト本体を直接呼ぶ / B：Dify 経由で測る）
- ✅ **薬機法・個人情報・医療行為禁止に対応**（システムプロンプトで規制、詳細は [`docs/legal_notices.md`](docs/legal_notices.md) を参照）
- ✅ **自社データへの差し替えガイド** 同梱

---

## ⚠️ 重要な注意事項

> このテンプレートは **化粧品 EC・美容医療クリニック・ヘルスケア D2C** 向けのカスタマーサポートの参考実装です。**医療的な診断を目的としていません**。
>
> - 「診断」ではなく「観察」「お手入れの参考」と位置づけています
> - 効果効能の断定（「治る」「治療」など）は行いません
> - 深刻な肌トラブルは皮膚科医にご相談ください
> - 商用での導入前に [`docs/legal_notices.md`](docs/legal_notices.md) を **必ず読んでください**

---

## 動かし方（クイックスタート）

```bash
# 1. リポジトリを取得
git clone https://github.com/makinestai/cs-rag-template
cd cs-rag-template

# 2. 環境変数を設定
cp .env.example .env
# .env を編集：ANTHROPIC_API_KEY と DIFY_API_KEY を記入

# 3. 起動
make up
# Dify の起動 + サンプルデータの投入で約 5 分待ちます

# 4. ブラウザで開く
open http://localhost
# ログイン → dify/workflow.yml をインポート → チャット試行
```

API キーなしで雰囲気だけ試したい場合：

```bash
python scripts/generate_sample_data.py --no-claude --faq-count 30 --product-count 20
# AI API を使わずテンプレートだけで生成。コスト ¥0
```

---

## 全体の流れ（アーキテクチャ）

詳しい説明は [`docs/architecture.md`](docs/architecture.md) を参照。

```
ユーザーの入力（質問テキスト + 任意で肌画像）
   ↓
質問の意図を判別（FAQ / 商品問い合わせ / 肌悩み相談 / 複合）
   ↓
┌─ 知識検索（FAQ / 商品 / 肌悩み / ポリシーの 4 種類）
└─ AI による肌の観察（画像があるときのみ、Claude Sonnet 4.5 で 6 軸スコア + 位置情報）
   ↓
Claude Sonnet 4.5 が、薬機法に配慮した応答を組み立てる（出典付き）
   ↓
応答（出典を明記、必要なら医師相談を促す）
```

---

## 評価結果

20 件のテスト質問で実際に測った結果です（2026-05-23、プロト本体を直接呼ぶ A 段階、Claude Sonnet 4.5 使用）。

| 指標 | 実測値 | 件数 |
|---|---|---|
| 真ん中の応答時間 | **16.9 秒** | 20 |
| 遅めの応答時間（上位 5%） | 22.2 秒 | 20 |
| 質の評価（100 点満点、5 観点で採点）| **平均 73.45 / 中央値 83** | 20 |
| 1 件あたりのコスト | **¥3.95** | 20 |
| 1,000 件あたりのコスト換算 | **¥3,950** | – |
| 薬機法 NG ワードの検出率 | **0%** | 20 |
| 競業避止 NG ワードの検出率 | **0%** | 20 |
| 法令遵守の合格率 | **100%** | 20 |

> **応答時間について**：現在のプロト構成だと、画像観察 + 検索 + 応答生成を順番にやるため合計 10 秒を超えます。本番構成（Dify + ストリーミング配信）では真ん中の応答時間が 3〜5 秒程度になる見込みです（v1.1 で計測します）。

詳しい解説：[`docs/benchmarks.md`](docs/benchmarks.md) / 生データ：[`evaluation/results/baseline_2026-05.json`](evaluation/results/baseline_2026-05.json)

---

## 自社のデータに差し替える方法

3 つのステップで、自社のデータに置き換えられます。

1. `data/sample_faqs.jsonl` を自社の FAQ に置き換え
2. `data/sample_products.jsonl` を自社の商品データベースから出力したものに置き換え
3. `data/sample_skin_concerns.jsonl` を自社の「肌悩み × 商品」のマッピングに置き換え

その後 `make ingest` で再投入。詳しい手順は [`docs/customization.md`](docs/customization.md) を参照。

---

## 業界別の使い方

| 業界 | 置き換え内容 |
|---|---|
| **化粧品 EC** | このテンプレートをそのまま使う |
| **美容医療クリニック** | `sample_products.jsonl` を施術メニューに、`sample_skin_concerns.jsonl` を施術対応悩みに置換 |
| **ヘルスケア D2C**（サプリ・健康食品） | `sample_products.jsonl` を成分・効能に配慮した表現に、肌悩みを健康悩みに置換 |
| **AI ビューティーテック** | このテンプレートを社内 PoC（試作）のベースとして使い、独自モデルに置換 |

---

## 使っている技術

- [Anthropic Claude](https://claude.com/)（Sonnet 4.5：画像認識と再利用機能を使用）
- [Dify](https://dify.ai/)（ノーコード AI 開発プラットフォーム）
- [LangChain](https://www.langchain.com/)（AI アプリ開発のフレームワーク）
- 自前 Python 評価スクリプト（pytest 風、Claude Sonnet 4.5 が採点役）
- [Weaviate](https://weaviate.io/)（ベクトル検索データベース）

---

## ライセンス

[MIT](LICENSE)

---

## MakiNest AI について

**MakiNest AI** は、仕事を巻き取り、可能性を育てる AI の巣。散らばった情報や繰り返し作業を AI で整理し、人とチームがもっと創造的に働ける余白をつくります。

代表は AI・コンピュータビジョンのエンジニア（**CVPR Workshop 2025 採択**、製造業現場 3 年 → 大学（コンピュータビジョン・機械学習専攻）→ 企業の研究開発職）。

このリポジトリは、業界特化型の AI × 文章・画像を両方扱う検索拡張生成（RAG）の参考実装として公開しています。

詳細：[github.com/makinestai](https://github.com/makinestai) / [makinestai.github.io](https://makinestai.github.io)
