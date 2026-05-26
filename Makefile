# Customer Support RAG Template - Makefile (v2.9.3 美容業界版)
#
# Usage:
#   make up                  # Dify + サンプルデータ自動投入で起動
#   make down                # 停止
#   make ingest              # サンプルデータを Knowledge に投入
#   make evaluate            # 20 テストケースで評価実行 (A 段階 / direct mode)
#   make evaluate-smoke      # 5 ケース スモーク評価
#   make evaluate-baseline   # baseline_YYYY-MM.json を生成
#   make evaluate-dify       # B 段階 (Dify workflow API 経由) サブセット評価
#   make generate-data       # サンプルデータ再生成
#   make clean               # データボリューム削除（注意）

.PHONY: help up down ingest evaluate evaluate-smoke evaluate-baseline evaluate-dify generate-data clean

PYTHON := $(shell test -f ../../.venv/bin/python && echo ../../.venv/bin/python || echo python)

help:
	@echo "Customer Support RAG Template (v2.9.3 美容業界集中版)"
	@echo ""
	@echo "Available targets:"
	@echo "  make up                  - Dify + サンプルデータ自動投入で起動"
	@echo "  make down                - 停止"
	@echo "  make ingest              - サンプルデータを Knowledge に投入"
	@echo "  make evaluate            - 20 ケースで評価実行 (A 段階, ~¥80-100)"
	@echo "  make evaluate-smoke      - 5 ケース スモーク評価 (~¥15)"
	@echo "  make evaluate-baseline   - baseline_YYYY-MM.json を生成"
	@echo "  make evaluate-dify       - B 段階 (Dify 経由) サブセット評価 (~¥30)"
	@echo "  make generate-data       - サンプルデータ再生成"
	@echo "  make clean               - データボリューム削除（注意）"

up:
	@echo "[1/3] Dify 起動..."
	docker compose up -d
	@echo "[2/3] Dify 起動待ち（最大5分）..."
	@for i in $$(seq 1 60); do \
		if curl -sf http://localhost/console/api/setup > /dev/null 2>&1; then \
			echo "  Dify ready"; \
			break; \
		fi; \
		sleep 5; \
	done
	@echo "[3/3] サンプルデータ投入..."
	$(PYTHON) scripts/ingest.py
	@echo ""
	@echo "✅ 起動完了！ http://localhost で初期セットアップ → workflow.yml をインポート"

down:
	docker compose stop

ingest:
	$(PYTHON) scripts/ingest.py

evaluate: evaluate-baseline

evaluate-smoke:
	$(PYTHON) scripts/evaluate.py --mode direct --smoke

evaluate-baseline:
	$(PYTHON) scripts/evaluate.py --mode direct --limit 20 \
		--output evaluation/results/baseline_$$(date +%Y-%m).json

evaluate-dify:
	$(PYTHON) scripts/evaluate.py --mode dify --limit 5

generate-data:
	$(PYTHON) scripts/generate_sample_data.py \
		--faq-count $${SAMPLE_FAQ_COUNT:-30} \
		--product-count $${SAMPLE_PRODUCT_COUNT:-30} \
		--lang $${SAMPLE_DATA_LANG:-ja}

clean:
	@echo "⚠️  全データを削除します（Dify ユーザー / Knowledge / 会話履歴）"
	@read -p "本当に削除しますか? (yes/no): " confirm; \
	if [ "$$confirm" = "yes" ]; then \
		docker compose down -v; \
		echo "削除完了"; \
	else \
		echo "中止"; \
	fi
