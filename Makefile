# Customer Support RAG Template - Makefile
#
# Usage:
#   make up         # Dify + サンプルデータ自動投入で起動
#   make down       # 停止
#   make ingest     # サンプルデータを Knowledge に投入
#   make evaluate   # 50 テストケースで評価実行
#   make benchmark  # 性能ベンチマーク
#   make generate-data  # サンプルデータ再生成
#   make clean      # データボリューム削除（注意）

.PHONY: help up down ingest evaluate benchmark generate-data clean

help:
	@echo "Customer Support RAG Template"
	@echo ""
	@echo "Available targets:"
	@echo "  make up            - Dify + サンプルデータ自動投入で起動"
	@echo "  make down          - 停止"
	@echo "  make ingest        - サンプルデータを Knowledge に投入"
	@echo "  make evaluate      - 50 テストケースで評価実行"
	@echo "  make benchmark     - 性能ベンチマーク（latency/cost/accuracy）"
	@echo "  make generate-data - サンプルデータ再生成"
	@echo "  make clean         - データボリューム削除（注意）"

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
	python scripts/ingest.py
	@echo ""
	@echo "✅ 起動完了！ http://localhost で初期セットアップ → workflow.yml をインポート"

down:
	docker compose stop

ingest:
	python scripts/ingest.py

evaluate:
	python scripts/evaluate.py --test-cases evaluation/test_cases.yaml

benchmark:
	python scripts/benchmark.py --output evaluation/results/benchmark_$$(date +%Y-%m-%d).json

generate-data:
	python scripts/generate_sample_data.py \
		--faq-count $${SAMPLE_FAQ_COUNT:-100} \
		--order-count $${SAMPLE_ORDER_COUNT:-1000} \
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
