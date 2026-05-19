# Customer Support RAG Template

> **Production-ready RAG-based customer support chatbot template for e-commerce.**
> Built with Anthropic Claude API + Dify + LangChain.
> **Fork → `make up` → working demo in 1 hour.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Dify](https://img.shields.io/badge/Dify-1.x-blue)](https://dify.ai/)
[![Claude](https://img.shields.io/badge/Claude-Sonnet_4.5-purple)](https://claude.com/)

---

## What's included

- ✅ **Working Dify workflow** — importable `.yml`, no manual setup needed
- ✅ **Sample data**: 100 FAQs / 1,000 orders / 3 policy docs（架空データ、個人情報ゼロ）
- ✅ **One-shot data ingestion** — `make ingest` で Knowledge に投入
- ✅ **Evaluation harness** — promptfoo + 50 test cases
- ✅ **Performance benchmarks** — latency / accuracy / cost を実測
- ✅ **Production deployment guide** — AWS / GCP / On-prem
- ✅ **Customization guide** for your data

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/aiops-studio/cs-rag-template
cd cs-rag-template

# 2. Configure
cp .env.example .env
# Edit .env: add ANTHROPIC_API_KEY

# 3. Start
make up
# Wait ~5 min for Dify + sample data ingestion

# 4. Open
open http://localhost
# Login, import dify/workflow.yml, run chat
```

---

## Architecture

（Mermaid 構成図 — `docs/architecture.md` 参照）

ユーザー → nginx → Dify Web → Dify API → (Knowledge: Weaviate + FAQ/Orders/Policies) + Anthropic Claude API → 応答

---

## Evaluation Results

| Metric | Value | Test Cases |
|---|---|---|
| Average latency | TBD ms | 50 |
| Accuracy (5-axis rubric) | TBD / 100 | 50 |
| Cost per request | ¥TBD | 50 |
| Cost per 1,000 requests | ¥TBD | – |

詳細：`docs/benchmarks.md`

---

## Customization for your data

3 ステップで自社データに置き換え：

1. `data/sample_faqs.jsonl` → 自社 FAQ に置換
2. `data/sample_orders.jsonl` → 自社注文 DB から export
3. `data/sample_policies/` → 自社ポリシー文書に置換

`make ingest` で再投入。

詳細：`docs/customization.md`

---

## Industry Use Cases

このテンプレは **データを置き換えるだけ** で以下に応用可能：

| 業界 | 置き換え内容 |
|---|---|
| **E-commerce customer support** | このテンプレそのまま |
| **Insurance Q&A** | `sample_policies/` を保険約款に置換 |
| **Internal IT helpdesk** | `sample_faqs.jsonl` を社内 FAQ に置換 |
| **Legal document inquiry** | `sample_orders.jsonl` を契約書 DB に置換 |

---

## Built with

- [Anthropic Claude](https://claude.com/) (Sonnet 4.5)
- [Dify](https://dify.ai/)
- [LangChain](https://www.langchain.com/)
- [promptfoo](https://www.promptfoo.dev/) for evaluation
- [Weaviate](https://weaviate.io/) for vector storage

---

## License

[MIT](LICENSE)

---

## About AIOps Studio

AIOps Studio は、中堅企業の業務オペレーションを生成AI でエージェント化する専門スタジオです。
本リポジトリは、業務特化 RAG の参考実装として公開しています。

詳細：[github.com/aiops-studio](https://github.com/aiops-studio)
