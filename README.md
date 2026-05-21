# Beauty AI Customer Support Template

> **Production-ready マルチモーダル AI カスタマーサポート テンプレ for 化粧品 EC・美容医療・ヘルスケア D2C**
> Built with Anthropic Claude API (Sonnet 4.5 vision) + Dify + LangChain.
> **CVPR Workshop 2025 採択者による実装**。Fork → `make up` → 1時間で動くデモ。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Dify](https://img.shields.io/badge/Dify-1.x-blue)](https://dify.ai/)
[![Claude](https://img.shields.io/badge/Claude-Sonnet_4.5_vision-purple)](https://claude.com/)
[![CI](https://github.com/aiops-studio/cs-rag-template/actions/workflows/ci.yml/badge.svg)](https://github.com/aiops-studio/cs-rag-template/actions)

---

## What's included

- ✅ **Working Dify workflow**（importable `.yml`、5 ステップ：意図分類 → Knowledge 検索 × 3 + 肌画像観察 → 薬機法配慮応答）
- ✅ **AI 肌観察パイプライン**（Claude Sonnet 4.5 vision、5 軸：ニキビ・シミ・赤み・毛穴・乾燥）
- ✅ **サンプルデータ**：化粧品 FAQ 50 + 商品 30 + 肌悩み相談 20 + ポリシー 3（**全部架空・個人情報ゼロ**）
- ✅ **One-shot data ingestion**：`make ingest` で Knowledge に投入
- ✅ **Evaluation harness**：promptfoo + 20 テストケース（FAQ 8 + 商品 5 + 肌診断 5 + 複合 2）
- ✅ **Performance benchmarks**：latency / accuracy / cost 実測
- ✅ **薬機法・個人情報・医療行為禁止対応**：System Prompt で必須化、`docs/legal_notices.md` 参照
- ✅ **Customization guide** for your data

---

## ⚠️ Important Disclaimers

> このテンプレは **化粧品 EC・美容医療クリニック・ヘルスケア D2C** 向けのカスタマーサポート参考実装です。**医療診断を目的としていません**。
>
> - 「診断」ではなく「観察」「ケアの参考」として位置付けています
> - 効能効果の断定（「治る」「治療」等）は行いません
> - 深刻な肌トラブルは皮膚科医にご相談ください
> - 商用デプロイ前に [`docs/legal_notices.md`](docs/legal_notices.md) を**必読**

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/aiops-studio/cs-rag-template
cd cs-rag-template

# 2. Configure
cp .env.example .env
# Edit .env: add ANTHROPIC_API_KEY (and DIFY_API_KEY)

# 3. Start
make up
# Wait ~5 min for Dify + サンプルデータ ingestion

# 4. Open
open http://localhost
# Login, import dify/workflow.yml, run chat
```

API key なしで雰囲気を試したい場合：
```bash
python scripts/generate_sample_data.py --no-claude --faq-count 30 --product-count 20
# API ¥0、テンプレベースで生成
```

---

## Architecture

詳細：[`docs/architecture.md`](docs/architecture.md)

```
ユーザー入力（質問テキスト + 任意で肌画像）
   ↓
意図分類（FAQ / 商品問い合わせ / 肌悩み相談 / 複合）
   ↓
┌─ Knowledge 検索 × 3（FAQ / Products / Skin Concerns / Policies）
└─ AI 肌観察（画像あり時のみ、Claude Sonnet 4.5 vision、5 軸スコア）
   ↓
Claude Sonnet 4.5（薬機法配慮 SYSTEM_PROMPT で応答 + 引用付与）
   ↓
応答（出典 + 医師相談推奨が必要時）
```

---

## Evaluation Results

| Metric | Value | Test Cases |
|---|---|---|
| Average latency | TBD ms | 20 |
| Accuracy (5-axis rubric) | TBD / 100 | 20 |
| Cost per request | ¥TBD | 20 |
| Cost per 1,000 requests | ¥TBD | – |
| 薬機法 NG ワード検出率 | TBD% | 20 |

詳細：[`docs/benchmarks.md`](docs/benchmarks.md)

---

## Customization for your data

3 ステップで自社データに置換：

1. `data/sample_faqs.jsonl` → 自社 FAQ に置換
2. `data/sample_products.jsonl` → 自社商品 DB から export
3. `data/sample_skin_concerns.jsonl` → 自社の肌悩み × 商品マッピングに置換

`make ingest` で再投入。詳細：[`docs/customization.md`](docs/customization.md)

---

## Industry Use Cases

| 業界 | 置き換え内容 |
|---|---|
| **化粧品 EC** | このテンプレそのまま |
| **美容医療クリニック** | `sample_products.jsonl` を施術メニューに、`sample_skin_concerns.jsonl` を施術対応悩みに置換 |
| **ヘルスケア D2C**（サプリ・健康食品） | `sample_products.jsonl` を成分・効能配慮表現に、肌悩みを健康悩みに置換 |
| **AI ビューティーテック** | このテンプレを社内 PoC のベースに、独自モデルに置換 |

---

## Built with

- [Anthropic Claude](https://claude.com/) (Sonnet 4.5 with **vision**)
- [Dify](https://dify.ai/)
- [LangChain](https://www.langchain.com/)
- [promptfoo](https://www.promptfoo.dev/) for evaluation
- [Weaviate](https://weaviate.io/) for vector storage

---

## License

[MIT](LICENSE)

---

## About AIOps Studio

AIOps Studio は、中堅企業の業務オペレーションを生成 AI でエージェント化する専門スタジオです。

代表は AI / コンピュータビジョンエンジニア（**CVPR Workshop 2025 採択**、製造業現場 3年 → 大学（CV / 機械学習専攻）→ 企業の研究開発職）。

本リポジトリは、業務特化 AI × マルチモーダル RAG の参考実装として公開しています。

詳細：[github.com/aiops-studio](https://github.com/aiops-studio)
