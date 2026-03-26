# Character Decomposition Tool

筆劃編輯器 - 中文筆劃提取與編輯工具

## 功能

- 下載教育部筆順學習網的筆順資源
- 自動提取筆劃（透過影像比對）
- SVG 筆劃編輯與變換（旋轉、鏡像、縮放）
- 進度條顯示（下载/提取過程）

## 安裝

```bash
uv sync
```

## 執行

```bash
uv run python api.py
```

瀏覽器訪問 http://localhost:8080

## 進度條功能

### 實現方式

使用 Server-Sent Events (SSE) 实现实时进度更新：

1. **後端** (`api.py`):
   - `ProgressManager` 类：管理 SSE 事件队列
   - `/api/progress/{character}` 端点：流式传输进度事件
   - 下载/提取过程中通过 callback 发送进度

2. **前端** (`static/index.html`):
   - EventSource 监听 SSE 事件
   - 转圈动画 + 进度条显示
   - 完成後自动隐藏

### 事件格式

```json
{
  "event": "progress",
  "stage": "download",
  "step": 1,
  "total_steps": 2,
  "percent": 50.0,
  "message": "下載中: 1/2"
}
```

### 线程安全

- 使用 `queue.Queue` 在线程中传递事件
- `ensure_async_queue()` 将同步事件转为异步
- `asyncio.to_thread()` 运行阻塞操作

## License

MIT
