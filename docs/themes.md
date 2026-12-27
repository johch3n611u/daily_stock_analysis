# 板块自选分析（--themes）

按板块（光通信 / 晶片 / 電力 / 儲存 / 算力 等）自动展开成分股分析，并在报告最前面生成「板块日报」汇总。

## 配置

默认读取仓库根目录 `config/themes.json`，格式为 `板块名 -> 股票代码列表`：

```json
{
  "光通信": ["COHR", "LITE", "AAOI", "CIEN"],
  "晶片": ["NVDA", "AMD", "AVGO", "TSM", "ARM"],
  "電力": ["VST", "CEG", "NRG", "SMR", "XE"],
  "儲存": ["MU", "WDC", "STX", "SNDK"],
  "算力": ["CRWV", "IREN", "HIVE", "CLSK", "BTDR"]
}
```

可用 `.env` 的 `THEME_WATCHLIST_FILE` 指向自定义 JSON 文件；同一代碼可出现在多个板块，展开时自动去重。

## 使用

```bash
python main.py --themes all --no-notify                  # 分析全部板块，只保存报告
python main.py --themes 光通信,晶片,電力                 # 只分析指定板块并推送
python main.py --themes 光通信 --stocks 0050.TW,QQQ     # 板块 + 额外自选股合并分析
python main.py --themes all --force-run                 # 非交易日强制运行
```

- 展开后的每只股票都走既有完整分析流程：新闻面（需配置 SerpAPI/Tavily 或本地资讯源）、技术面、短/中/长期展望（`short_term_outlook` / `medium_term_outlook` / `long_term_outlook`）、白话版总结。
- 报告开头新增 `# 🧩 板块日报`：板块总览表（均分、平均涨跌、买入/观望/卖出数、最强标的）+ 每个板块的成分股名单与一句话；随后是原有完整个股报告，字段与既有 `STOCK_LIST` 日報一致。
- GitHub Actions：到 Settings → Variables 新增 `THEMES`（例如 `all` 或 `光通信,晶片`）；设置后每日任务会以 `--themes <THEMES> --stocks <STOCK_LIST>` 运行，原本 `0050.TW,QQQ` 與板塊成分股一起分析。不设置 `THEMES` 时行为与原来完全相同。
- 非交易日（周末/休市）会按现有交易日检查跳过，需加 `--force-run`。

## 注意

- 本地 `.env` 未配置 `SERPAPI_API_KEYS` / `TAVILY_API_KEYS` 时，美股小型股的新聞面会显示数据缺失（与 `STOCK_LIST` 一致）；GitHub Actions 的 secrets 已配置。
- 板块配置中的无效代码会在启动时明确报错并列出可选板块，不会静默跳过。
