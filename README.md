# eng-spec-mcp

把交通部「公路工程施工規範」（111 年 12 月版）做成 MCP Server，背後用 LangGraph 實作 Agentic RAG，以 Langfuse 追蹤與評估，部署到 GCP Cloud Run。

> 進行中。README 會在第 7 關完整改寫。

## 資料

規範 PDF 不放進 repo。取得各篇 PDF 後放在同一個資料夾，執行：

```bash
uv run python -m eng_spec.ingest.copy_local <PDF 資料夾>   # 複製到 data/raw/
uv run python -m eng_spec.ingest.parse                     # 切塊到 data/chunks/
```
## 已知限制（第 1 關）

解析結果：106 章、4,347 個條文節點，golden set 35 題的標準答案全部找得到。
以下問題刻意延後，等第 2 關的 Hit@5 顯示有影響再處理：

- **規範跳號**：例如 02743 從 2.6.5 跳到 2.6.7。目前的順序規則會拒絕跳號，約 39 個真條號被併進前一節的內文。
- **頁首與頁碼雜訊**：每頁的章碼頁碼（如 `03053-6`）和頁碼（如 `6-9`）仍留在內文裡，共約 1,900 行。
- **表格被攤平**：例如表 03110-1 的拆模時間變成一串數字，golden set 的「表格」題型用來追蹤這個問題。
- **斷行與重複片段**：PDF 斷行沒有接回，部分頁面的文字層有重複片段。