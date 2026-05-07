# FinLens 财报智析

A股财务报表 AI 深度分析工具，基于 AKShare + DeepSeek + React 构建。

## 功能特性

- 自动获取 A 股近 2 年（8 个季度）财务数据
  - 利润表、资产负债表、现金流量表、主要财务指标
- 用户可指定重点关注方向（如存货周转、毛利率趋势）
- 支持多轮对话，会话内保留完整上下文
- 手动开启新会话，历史会话独立保存

## 环境要求

- Python 3.11+
- Node.js 18+
- DeepSeek API Key

## 快速启动

### 第一步：配置 API Key

编辑 `backend/config.json`，填入你的 DeepSeek API Key：
```json
{
  "api_key": "sk-你的key",
  "model": "deepseek-v4-pro",
  "base_url": "https://api.deepseek.com"
}
```

也可以通过环境变量 `DEEPSEEK_API_KEY` 设置（config.json 优先级更高）。

### 第二步：运行启动脚本

```bash
bash start.sh
```

脚本会自动:
1. 安装 Python 依赖
2. 安装 Node.js 依赖
3. 启动后端（端口 8000）
4. 启动前端（端口 3000）
5. 打开浏览器

按 Ctrl+C 可一键停止所有服务。

### 手动启动

**后端**：
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000
```

**前端**（新开一个终端窗口）：
```bash
cd frontend
npm install
npm run dev
```

浏览器访问：http://localhost:3000

## 使用方法

1. 输入股票代码（如 `600519`）和股票名称（如 `贵州茅台`）
2. 可选填写「重点关注」，如：`重点关注存货周转率、毛利率变化趋势`
3. 点击「开始分析」，等待 AI 获取数据并生成分析报告（约 30-60 秒）
4. 在对话框中继续追问，AI 会记住本次会话的财报数据和对话历史
5. 点击「新分析」可开启全新会话

## 数据来源

财务数据通过 [AKShare](https://akshare.akfamily.xyz/) 从新浪财经获取，免费使用。

## 项目结构

```
finlens/
├── backend/
│   ├── main.py          # FastAPI 后端（数据获取 + AI 对话）
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx      # React 主组件
│   │   ├── App.css      # 样式
│   │   └── main.jsx     # 入口
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── start.sh             # 一键启动脚本
└── README.md
```

## 常见问题

**Q: 数据获取失败？**
A: AKShare 依赖新浪财经接口，偶发超时属正常，重试即可。部分冷门股票数据可能不完整。

**Q: 分析速度慢？**
A: 首次分析需获取 4 张报表并调用 Claude API，约需 30-60 秒。后续追问更快。

**Q: 会话数据会丢失吗？**
A: 当前版本会话保存在内存中，重启后端后会清空。如需持久化，可将 `sessions` 字典改为 SQLite 存储。
