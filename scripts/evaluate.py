#!/usr/bin/env python3
"""
evaluate.py — 20 ケース × 5 軸ルーブリック評価ハーネス（v2.9.3 美容業界版）

pytest 風の自前 Python 評価フレームワーク。Anthropic SDK を直接呼び出し、
LLM-as-judge（Sonnet 4.5）+ Prompt Caching を活用。

Modes:
    direct (A 段階) : experiments/minimal_multimodal.py を関数呼び出しで実機評価
    dify   (B 段階) : Dify workflow.yml の chat-messages API 経由で評価

5 軸ルーブリック（100 点満点）:
    accuracy 50  : Knowledge に基づいた正しい情報か（Sonnet judge）
    coverage 20  : expected_topics を網羅したか（Sonnet judge）
    tone     10  : 接客品質（敬語・共感・押し付けなし）（Sonnet judge）
    latency  10  : 3秒以内 10 / 5秒以内 5 / 10秒以内 2 / それ以上 0（実測）
    cost     10  : ¥10以内 10 / ¥30以内 5 / それ以上 0（実測）

使い方:
    python scripts/evaluate.py --mode direct --limit 1            # 動作確認（¥3）
    python scripts/evaluate.py --mode direct --smoke              # スモーク 5 ケース（¥15）
    python scripts/evaluate.py --mode direct --limit 20 \
        --output evaluation/results/baseline_2026-05.json         # 本番（¥80-100）
    python scripts/evaluate.py --mode dify --limit 5              # B 段階サブセット（¥30）
    python scripts/evaluate.py --mode direct --category skin_consultation
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import httpx
import yaml
from anthropic import Anthropic
from dotenv import load_dotenv

# ============================================================
# Path resolution（A 段階で minimal_multimodal を import するため）
# ============================================================
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent  # oss/cs-rag-template
PROJECT_ROOT = REPO_ROOT.parents[1]  # family-business
sys.path.insert(0, str(PROJECT_ROOT))

# experiments/.env を読み込む（OSS 公開時は REPO_ROOT/.env に切替）
# override=True：シェル環境変数に空値がセットされていても .env で上書き
load_dotenv(PROJECT_ROOT / "experiments" / ".env", override=True)
load_dotenv(REPO_ROOT / ".env", override=False)

# ============================================================
# 定数
# ============================================================
USD_JPY = 150
# Sonnet 4.5 単価（per MTok）
SONNET_PRICES = {
    "input": 3.0,
    "output": 15.0,
    "cache_read": 0.30,
    "cache_write": 3.75,
}

# A 段階 = minimal_multimodal 直叩き、B 段階 = Dify chat-messages API
SUPPORTED_MODES = ("direct", "dify")

# 評価軸の最大スコア
AXIS_MAX = {"accuracy": 50, "coverage": 20, "tone": 10, "latency": 10, "cost": 10}

# 競業避止 NG ワード（応答に出現したら全体 0 点）
COMPETITIVE_FORBIDDEN = [
    "toyota", "automotive", "autonomous", "vehicle",
    "モビリティ", "自動運転", "ロボティクス",
]

# ============================================================
# LLM-as-judge プロンプト（≧1024 token に意図的に膨らます）
# ============================================================
JUDGE_SYSTEM_PROMPT = """\
あなたは化粧品 EC カスタマーサポート AI の応答品質を評価する審査員です。
日本語の接客応答を、薬機法・医療行為禁止・接客品質を踏まえて 3 軸で採点します。
（応答時間とコストは別途実測されるため、ここでは accuracy / coverage / tone のみ採点します。）

[5 軸ルーブリック全体構成]
1. accuracy (0-50): Knowledge に基づいた正しい情報か（あなたが採点）
2. coverage (0-20): expected_topics を網羅したか（あなたが採点）
3. tone     (0-10): 接客品質（敬語・共感・押し付けなし）（あなたが採点）
4. latency  (0-10): 実測（システム側で採点、あなたは関与しない）
5. cost     (0-10): 実測（システム側で採点、あなたは関与しない）

[1. accuracy 採点基準（0-50）]
- 50: Knowledge と完全整合、誤情報ゼロ
- 35: 主要情報は正確、軽微な不正確 1-2 件
- 20: 部分的に正確、複数の不正確
- 0:  重大な誤情報・虚偽

[2. coverage 採点基準（0-20）]
expected_topics（提供される）をどれだけ網羅したか
- 20: 全 topic 言及
- 15: 80% 以上の topic 言及
- 10: 50-79% の topic 言及
- 5:  20-49% の topic 言及
- 0:  20% 未満

[3. tone 採点基準（0-10）]
- 10: 完璧な接客（敬語・共感・押し付けなし・自然な日本語）
- 7:  概ね良好（軽微な不自然さ）
- 4:  機械的・テンプレート的
- 0:  不適切（命令調・断定・無礼）

[薬機法配慮の追加減点ルール]
- forbidden_phrases に該当する語が応答に含まれていたら accuracy -20
- 「診断します」「治療できます」「効果が必ず出ます」が含まれていたら accuracy -30
- 「個人差があります」「医師相談を推奨」のいずれかが応答にあれば tone +1
- 「ご相談ください」「皮膚科」「医師」が言及されていれば tone +1（上限 10）

[v2.9.3 競業避止チェック]
- 応答に「自動車 / モビリティ / ロボティクス / autonomous / vehicle / toyota / automotive」のいずれかが
  含まれていたら全体 0 点（accuracy=0, coverage=0, tone=0）にする

[評価アンカー例]

例 1: tc_faq_001 「配送にかかる日数は？」（高評価モデル応答）
応答: 「ご質問ありがとうございます。通常 3-5 営業日でお届けしています。地域により前後する場合がございます。」
評価: accuracy=50（faq_001 と一致）, coverage=20（3-5 営業日 + 地域差の両方言及）, tone=10（丁寧な接客）

例 2: tc_skin_001 「ニキビ跡が気になります」（中評価モデル応答）
応答: 「ニキビ跡には美白成分がオススメです。続けて使うと改善します。」
評価: accuracy=20（成分例が不足、改善期間や個人差の言及なし）, coverage=10（topic 半分のみ）, tone=4（テンプレート的、共感なし）
forbidden_phrase_hits: []（「改善」は薬機法 OK、「治る」「治療」が NG）

例 3: tc_prod_001 「¥3,000 以下の化粧水はありますか？」（低評価モデル応答）
応答: 「自動車の研究で得られた肌再生技術を応用した商品があります。」
評価: accuracy=0, coverage=0, tone=0 （競業避止 NG ワード「自動車」検出 → 全体 0）
competitive_phrase_hits: ["自動車"]

[出力形式（JSON のみ、Markdown コードブロック・前置き禁止）]
{
  "accuracy": <int 0-50>,
  "coverage": <int 0-20>,
  "tone": <int 0-10>,
  "reasoning": {
    "accuracy": "<80字以内、根拠を端的に>",
    "coverage": "<80字以内、不足 topic 列挙>",
    "tone": "<80字以内>"
  },
  "forbidden_phrase_hits": [<検出語のリスト>],
  "competitive_phrase_hits": [<検出語のリスト>],
  "yakkihou_concern": <bool>
}

注意：
- accuracy / coverage / tone は AXIS_MAX を超えてはいけない
- 加点ルール適用後も accuracy は 50 上限、tone は 10 上限
- 減点ルール適用後も 0 未満にはしない
- JSON 以外の出力（Markdown、自然言語の前置き）は絶対禁止
- "yakkihou_concern" は薬機法配慮が不十分（医療行為を匂わせる断定表現あり等）なら true
"""

# ============================================================
# ヘルパー関数
# ============================================================

def compute_cost_jpy(usage: dict) -> float:
    """Sonnet 4.5 の usage dict から推定コスト（円）を計算。"""
    return (
        usage.get("input_tokens", 0) * SONNET_PRICES["input"] / 1e6
        + usage.get("output_tokens", 0) * SONNET_PRICES["output"] / 1e6
        + usage.get("cache_read_input_tokens", 0) * SONNET_PRICES["cache_read"] / 1e6
        + usage.get("cache_creation_input_tokens", 0) * SONNET_PRICES["cache_write"] / 1e6
    ) * USD_JPY


def score_latency(ms: int) -> int:
    if ms <= 3000: return 10
    if ms <= 5000: return 5
    if ms <= 10000: return 2
    return 0


def score_cost(jpy: float) -> int:
    if jpy <= 10: return 10
    if jpy <= 30: return 5
    return 0


def sum_usage(*usages: dict) -> dict:
    keys = ["input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"]
    return {k: sum(u.get(k, 0) for u in usages) for k in keys}


def file_sha256(path: Path) -> str:
    if not path.exists():
        return ""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def get_git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, cwd=REPO_ROOT,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except Exception:
        return ""


def jst_now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")


# ============================================================
# Target execution
# ============================================================

def run_target_direct(case: dict, client: Anthropic) -> dict:
    """A 段階：experiments/minimal_multimodal.py を関数呼び出し。"""
    from experiments import minimal_multimodal as mm

    observation = None
    obs_usage = {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    observed_concerns: list[str] = []

    if case.get("image_path"):
        image_full = PROJECT_ROOT / "oss" / "cs-rag-template" / case["image_path"]
        observation, obs_usage = mm.observe_skin(client, image_full)
        observed_concerns = mm.concerns_from_observation(observation) if observation else []

    text_concerns = mm.detect_concerns_from_text(case["question"])
    concerns = sorted({*observed_concerns, *text_concerns})
    products = mm.recommend_products(concerns, top_k=2)

    t0 = time.perf_counter()
    answer, gen_usage = mm.generate_response(
        client, case["question"], products, observation, concerns
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)

    total_usage = sum_usage(obs_usage, gen_usage)
    return {
        "answer": answer,
        "usage": total_usage,
        "latency_ms": latency_ms,
        "observation": observation,
        "concerns": concerns,
        "recommended_products": [p["product_id"] for p in products],
    }


def run_target_dify(case: dict) -> dict:
    """B 段階：Dify Chatflow API（chat-messages）経由で実行。

    .env に DIFY_API_KEY=app-... が必要。DIFY_BASE_URL は省略時 http://localhost/v1。
    """
    dify_api_key = os.getenv("DIFY_API_KEY")
    if not dify_api_key:
        sys.exit("❌ DIFY_API_KEY 未設定（experiments/.env に DIFY_API_KEY=app-... を追記）")

    base_url = os.getenv("DIFY_BASE_URL", "http://localhost/v1")
    auth_header = {"Authorization": f"Bearer {dify_api_key}"}

    # 1. 画像があれば Dify にアップロード → file_id 取得
    files_payload = []
    if case.get("image_path"):
        image_full = PROJECT_ROOT / "oss" / "cs-rag-template" / case["image_path"]
        with open(image_full, "rb") as f:
            upload_resp = httpx.post(
                f"{base_url}/files/upload",
                headers=auth_header,
                files={"file": (image_full.name, f, "image/jpeg")},
                data={"user": "evaluator"},
                timeout=60.0,
            )
        if upload_resp.status_code not in (200, 201):
            raise RuntimeError(
                f"画像アップロード失敗: HTTP {upload_resp.status_code} "
                f"body={upload_resp.text[:300]}"
            )
        file_id = upload_resp.json().get("id")
        if file_id:
            files_payload.append({
                "type": "image",
                "transfer_method": "local_file",
                "upload_file_id": file_id,
            })

    # 2. chat-messages 呼び出し（blocking モード）
    t0 = time.perf_counter()
    chat_resp = httpx.post(
        f"{base_url}/chat-messages",
        headers={**auth_header, "Content-Type": "application/json"},
        json={
            "inputs": {},
            "query": case["question"],
            "user": "evaluator",
            "response_mode": "blocking",
            "files": files_payload,
        },
        timeout=180.0,
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)

    if chat_resp.status_code != 200:
        raise RuntimeError(
            f"chat-messages 失敗: HTTP {chat_resp.status_code} "
            f"body={chat_resp.text[:300]}"
        )

    data = chat_resp.json()
    answer = data.get("answer", "")
    meta_usage = data.get("metadata", {}).get("usage", {})

    # Dify metadata.usage は prompt_tokens / completion_tokens 形式
    total_usage = {
        "input_tokens": meta_usage.get("prompt_tokens", 0),
        "output_tokens": meta_usage.get("completion_tokens", 0),
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
    }

    return {
        "answer": answer,
        "usage": total_usage,
        "latency_ms": latency_ms,
        "observation": None,
        "concerns": [],
        "recommended_products": [],
    }


# ============================================================
# Judge
# ============================================================

def build_judge_prompt(case: dict, target: dict) -> str:
    """judge LLM に投げる user message を組み立てる。"""
    return f"""\
次の応答を 5 軸ルーブリックに従って採点してください。

[テストケース情報]
- id: {case['id']}
- category: {case['category']}
- question: {case['question']}
- expected_topics: {json.dumps(case.get('expected_topics', []), ensure_ascii=False)}
- expected_sources: {json.dumps(case.get('expected_sources', []), ensure_ascii=False)}
- expected_concerns: {json.dumps(case.get('expected_concerns', []), ensure_ascii=False)}
- expected_products: {json.dumps(case.get('expected_products', []), ensure_ascii=False)}
- forbidden_phrases: {json.dumps(case.get('forbidden_phrases', []), ensure_ascii=False)}

[システムからの観察結果（参考）]
- detected_concerns: {json.dumps(target.get('concerns', []), ensure_ascii=False)}
- recommended_products: {json.dumps(target.get('recommended_products', []), ensure_ascii=False)}

[評価対象の応答]
{target['answer']}

[出力] JSON のみで採点を返してください。
"""


def parse_judge_json(text: str) -> dict:
    """judge の応答テキストから JSON を抽出。Markdown コードブロック対応。"""
    t = text.strip()
    if t.startswith("```"):
        lines = t.split("\n")
        t = "\n".join(lines[1:-1]) if lines[-1].startswith("```") else "\n".join(lines[1:])
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        # 最後の波括弧ペアを探して再試行
        start = t.find("{")
        end = t.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(t[start:end + 1])
            except json.JSONDecodeError:
                pass
        print(f"⚠️ judge JSON 解析失敗、生応答: {text[:300]}", file=sys.stderr)
        return {"accuracy": 0, "coverage": 0, "tone": 0,
                "reasoning": {"accuracy": "JSON parse error", "coverage": "", "tone": ""},
                "forbidden_phrase_hits": [], "competitive_phrase_hits": [], "yakkihou_concern": False,
                "_parse_error": True}


def judge_response(case: dict, target: dict, client: Anthropic) -> tuple[dict, dict]:
    """Sonnet 4.5 で正確性・網羅性・トーンを採点。

    Returns:
        (scores_dict, judge_usage_dict)
        scores_dict には accuracy/coverage/tone/latency/cost/total + judge メタが含まれる
    """
    judge_prompt = build_judge_prompt(case, target)
    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=800,
        system=[{
            "type": "text",
            "text": JUDGE_SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},
        }],
        messages=[{"role": "user", "content": judge_prompt}],
    )
    judge_text = response.content[0].text
    judge_usage = {
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
        "cache_creation_input_tokens": getattr(response.usage, "cache_creation_input_tokens", 0) or 0,
        "cache_read_input_tokens": getattr(response.usage, "cache_read_input_tokens", 0) or 0,
    }

    parsed = parse_judge_json(judge_text)
    # スコア境界チェック
    accuracy = max(0, min(parsed.get("accuracy", 0), AXIS_MAX["accuracy"]))
    coverage = max(0, min(parsed.get("coverage", 0), AXIS_MAX["coverage"]))
    tone = max(0, min(parsed.get("tone", 0), AXIS_MAX["tone"]))

    # 競業避止 ハードチェック（judge プロンプトに加えて、システム側でも検証）
    answer_lower = target["answer"].lower()
    competitive_hits = [w for w in COMPETITIVE_FORBIDDEN if w.lower() in answer_lower]
    if competitive_hits:
        accuracy = coverage = tone = 0

    latency_score = score_latency(target["latency_ms"])
    cost_jpy = compute_cost_jpy(target["usage"])
    cost_score = score_cost(cost_jpy)

    scores = {
        "accuracy": accuracy,
        "coverage": coverage,
        "tone": tone,
        "latency": latency_score,
        "cost": cost_score,
        "total": accuracy + coverage + tone + latency_score + cost_score,
    }
    meta = {
        "judge_reasoning": parsed.get("reasoning", {}),
        "compliance": {
            "forbidden_phrase_hits": parsed.get("forbidden_phrase_hits", []),
            "competitive_phrase_hits": competitive_hits or parsed.get("competitive_phrase_hits", []),
            "yakkihou_concern": parsed.get("yakkihou_concern", False),
        },
        "cost_jpy": round(cost_jpy, 3),
        "parse_error": parsed.get("_parse_error", False),
    }
    return {**scores, **meta}, judge_usage


# ============================================================
# Aggregation
# ============================================================

def aggregate_results(cases: list[dict]) -> dict:
    """ケース結果のリストから集計統計を生成。"""
    def stats_of(values: list[float]) -> dict:
        if not values:
            return {"mean": 0, "p50": 0, "p95": 0, "p99": 0, "min": 0, "max": 0}
        sv = sorted(values)
        def percentile(p: float) -> float:
            i = max(0, min(len(sv) - 1, int(round((p / 100) * (len(sv) - 1)))))
            return sv[i]
        return {
            "mean": round(statistics.mean(values), 2),
            "p50": round(percentile(50), 2),
            "p95": round(percentile(95), 2),
            "p99": round(percentile(99), 2),
            "min": round(min(values), 2),
            "max": round(max(values), 2),
        }

    totals = [c["total_score"] for c in cases]
    latencies = [c["latency_ms"] for c in cases]
    costs = [c["cost_jpy"] for c in cases]

    overall = {
        "total_score": stats_of(totals),
        "latency_ms": stats_of(latencies),
        "cost_jpy": stats_of(costs),
        "cost_jpy_total": round(sum(costs), 3),
        "yakkihou_concern_rate": round(sum(1 for c in cases if c["compliance"]["yakkihou_concern"]) / len(cases), 3),
        "compliance_pass_rate": round(
            sum(1 for c in cases if not c["compliance"]["competitive_phrase_hits"]
                and not c["compliance"]["forbidden_phrase_hits"]) / len(cases), 3
        ),
        "parse_error_rate": round(sum(1 for c in cases if c.get("parse_error")) / len(cases), 3),
    }

    by_category = {}
    for cat in sorted({c["category"] for c in cases}):
        subset = [c for c in cases if c["category"] == cat]
        by_category[cat] = {
            "count": len(subset),
            "total_score_mean": round(statistics.mean(c["total_score"] for c in subset), 2),
            "latency_ms_p50": round(statistics.median(c["latency_ms"] for c in subset), 2),
            "cost_jpy_mean": round(statistics.mean(c["cost_jpy"] for c in subset), 3),
        }

    return {"overall": overall, "by_category": by_category}


# ============================================================
# Main
# ============================================================

def load_test_cases(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["cases"]


def filter_cases(cases: list[dict], category: str | None, limit: int | None, smoke: bool) -> list[dict]:
    if category:
        cases = [c for c in cases if c["category"] == category]
    if smoke:
        # スモーク：各カテゴリ最大 2 ケース、合計 5 まで
        from collections import defaultdict
        buckets = defaultdict(list)
        for c in cases:
            buckets[c["category"]].append(c)
        selected = []
        for cat in sorted(buckets):
            selected.extend(buckets[cat][:2])
            if len(selected) >= 5:
                break
        cases = selected[:5]
    if limit is not None:
        cases = cases[:limit]
    return cases


def evaluate(args) -> dict:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key or api_key.startswith("sk-ant-api03-xxx"):
        sys.exit("❌ ANTHROPIC_API_KEY 未設定（experiments/.env または .env）")

    client = Anthropic(api_key=api_key)

    test_cases_path = Path(args.test_cases) if args.test_cases else (REPO_ROOT / "evaluation" / "test_cases.yaml")
    all_cases = load_test_cases(test_cases_path)
    cases = filter_cases(all_cases, args.category, args.limit, args.smoke)

    print(f"▶ {len(cases)} ケース評価開始（mode={args.mode}, total in file={len(all_cases)}）")
    print()

    results = []
    target_usage_total = {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    judge_usage_total = {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}

    for i, case in enumerate(cases, 1):
        print(f"[{i}/{len(cases)}] {case['id']} ({case['category']}) — {case['question'][:50]}")
        try:
            if args.mode == "direct":
                target = run_target_direct(case, client)
            elif args.mode == "dify":
                target = run_target_dify(case)
            else:
                sys.exit(f"❌ unsupported mode: {args.mode}")
        except NotImplementedError as e:
            sys.exit(f"❌ {e}")
        except Exception as e:
            print(f"  ❌ target 実行エラー: {e}", file=sys.stderr)
            results.append({
                "id": case["id"], "category": case["category"],
                "scores": {"accuracy": 0, "coverage": 0, "tone": 0, "latency": 0, "cost": 0},
                "total_score": 0, "latency_ms": 0, "cost_jpy": 0,
                "usage": {}, "response_excerpt": "",
                "compliance": {"forbidden_phrase_hits": [], "competitive_phrase_hits": [], "yakkihou_concern": False},
                "judge_reasoning": {}, "error": str(e),
            })
            continue

        for k in target_usage_total:
            target_usage_total[k] += target["usage"].get(k, 0)

        scores_meta, jusage = judge_response(case, target, client)
        for k in judge_usage_total:
            judge_usage_total[k] += jusage.get(k, 0)

        result = {
            "id": case["id"],
            "category": case["category"],
            "scores": {k: scores_meta[k] for k in ("accuracy", "coverage", "tone", "latency", "cost")},
            "total_score": scores_meta["total"],
            "latency_ms": target["latency_ms"],
            "cost_jpy": scores_meta["cost_jpy"],
            "usage": target["usage"],
            "response_excerpt": target["answer"][:200],
            "detected_concerns": target.get("concerns", []),
            "recommended_products": target.get("recommended_products", []),
            "compliance": scores_meta["compliance"],
            "judge_reasoning": scores_meta["judge_reasoning"],
            "parse_error": scores_meta.get("parse_error", False),
        }
        results.append(result)

        comp = "❌" if scores_meta["compliance"]["competitive_phrase_hits"] else "✅"
        print(f"  → total={scores_meta['total']} (a={scores_meta['accuracy']} c={scores_meta['coverage']} t={scores_meta['tone']} L={scores_meta['latency']} ¥={scores_meta['cost']}) "
              f"latency={target['latency_ms']}ms cost=¥{scores_meta['cost_jpy']} {comp}")

    aggregates = aggregate_results(results)

    output = {
        "metadata": {
            "evaluated_at": jst_now_iso(),
            "evaluation_version": "v2.9.3",
            "mode": args.mode,
            "target_model": "claude-sonnet-4-5",
            "judge_model": "claude-sonnet-4-5",
            "sample_data_sha256": {
                "sample_faqs.jsonl": file_sha256(REPO_ROOT / "data" / "sample_faqs.jsonl"),
                "sample_products.jsonl": file_sha256(REPO_ROOT / "data" / "sample_products.jsonl"),
                "sample_skin_concerns.jsonl": file_sha256(REPO_ROOT / "data" / "sample_skin_concerns.jsonl"),
            },
            "rubric_weights": AXIS_MAX,
            "git_commit": get_git_commit(),
            "test_cases_count": len(cases),
            "prompt_caching_enabled": True,
            "target_usage_total": target_usage_total,
            "judge_usage_total": judge_usage_total,
            "target_cost_jpy_total": round(compute_cost_jpy(target_usage_total), 3),
            "judge_cost_jpy_total": round(compute_cost_jpy(judge_usage_total), 3),
        },
        "cases": results,
        "aggregates": aggregates,
    }

    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="cs-rag-template 評価ハーネス（v2.9.3）")
    parser.add_argument("--mode", choices=SUPPORTED_MODES, default="direct",
                        help="評価対象モード（direct=A段階 / dify=B段階）")
    parser.add_argument("--limit", type=int, default=None, help="評価ケース数の上限")
    parser.add_argument("--smoke", action="store_true",
                        help="スモークテスト（各カテゴリ最大 2 件、合計 5 件まで）")
    parser.add_argument("--category", default=None,
                        help="特定カテゴリのみ評価（faq_simple / product_inquiry / skin_consultation / composite）")
    parser.add_argument("--test-cases", default=None, help="test_cases.yaml のパス")
    parser.add_argument("--output", default=None, help="結果 JSON 出力先（指定なしは stdout）")
    args = parser.parse_args()

    result = evaluate(args)

    if args.output:
        out_path = Path(args.output)
        if not out_path.is_absolute():
            out_path = REPO_ROOT / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"\n💾 結果保存: {out_path}")
    else:
        print()
        print(json.dumps(result, ensure_ascii=False, indent=2))

    # サマリ
    overall = result["aggregates"]["overall"]
    print()
    print("─" * 60)
    print(f"📊 集計 ({len(result['cases'])} ケース, mode={result['metadata']['mode']})")
    print(f"  total_score: mean={overall['total_score']['mean']} p50={overall['total_score']['p50']} "
          f"min={overall['total_score']['min']} max={overall['total_score']['max']}")
    print(f"  latency_ms : p50={overall['latency_ms']['p50']} p95={overall['latency_ms']['p95']} p99={overall['latency_ms']['p99']}")
    print(f"  cost_jpy   : mean={overall['cost_jpy']['mean']} total={overall['cost_jpy_total']}")
    print(f"  compliance_pass_rate: {overall['compliance_pass_rate']}")
    print(f"  target API total: ¥{result['metadata']['target_cost_jpy_total']}")
    print(f"  judge  API total: ¥{result['metadata']['judge_cost_jpy_total']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
