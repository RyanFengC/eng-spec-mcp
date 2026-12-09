# eng-spec-mcp

把交通部「公路工程施工規範」（111 年 12 月版）做成 MCP Server，背後用 LangGraph 實作 Agentic RAG，以 Langfuse 追蹤與評估，部署到 GCP Cloud Run。

> 進行中。README 會在第 7 關完整改寫。

## 資料

規範 PDF 不放進 repo。取得各篇 PDF 後放在同一個資料夾，執行：

```bash
uv run python -m eng_spec.ingest.copy_local <PDF 資料夾>   # 複製到 data/raw/
uv run python -m eng_spec.ingest.parse                     # 切塊到 data/chunks/
```
