"""
FinLens - 财报分析工具后端
FastAPI + AKShare + DeepSeek
"""

import os
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional

import akshare as ak
import pandas as pd
from openai import OpenAI
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ── 加载配置 ────────────────────────────────────────────────────────────────────

CONFIG_PATH = Path(__file__).parent / "config.json"


def _load_config() -> dict:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


_config = _load_config()

DEEPSEEK_API_KEY = _config.get("api_key") or os.getenv("DEEPSEEK_API_KEY", "sk-xxx")
DEEPSEEK_BASE_URL = _config.get("base_url") or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = _config.get("model") or os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro")

app = FastAPI(title="FinLens API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL,
)

# 内存会话存储（重启后清空；如需持久化可改为 SQLite）
sessions: dict = {}


# ── 请求模型 ──────────────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    stock_code: str          # 如 "600519" 或 "000858"
    stock_name: str          # 如 "贵州茅台"
    focus: Optional[str] = ""  # 用户特别关注点

class ChatRequest(BaseModel):
    session_id: str
    message: str


# ── 数据获取层 ────────────────────────────────────────────────────────────────

def get_financial_data(stock_code: str) -> dict:
    """
    从 AKShare 获取近 2 年财报数据（8 个季度）
    返回利润表、资产负债表、现金流量表、主要指标
    """
    result = {}

    # 补全股票代码（上交所 sh，深交所 sz）
    full_code = _get_full_code(stock_code)

    # 1. 利润表
    try:
        df = ak.stock_financial_report_sina(stock=full_code, symbol="利润表")
        result["income_statement"] = _clean_df(df, 8)
    except Exception as e:
        result["income_statement"] = f"获取失败: {e}"

    # 2. 资产负债表
    try:
        df = ak.stock_financial_report_sina(stock=full_code, symbol="资产负债表")
        result["balance_sheet"] = _clean_df(df, 8)
    except Exception as e:
        result["balance_sheet"] = f"获取失败: {e}"

    # 3. 现金流量表
    try:
        df = ak.stock_financial_report_sina(stock=full_code, symbol="现金流量表")
        result["cash_flow"] = _clean_df(df, 8)
    except Exception as e:
        result["cash_flow"] = f"获取失败: {e}"

    # 4. 主要财务指标
    try:
        df = ak.stock_financial_analysis_indicator(symbol=stock_code, start_year="2022")
        result["key_metrics"] = _clean_df(df, 8)
    except Exception as e:
        result["key_metrics"] = f"获取失败: {e}"

    return result


def _get_full_code(code: str) -> str:
    """根据代码前缀判断市场"""
    if code.startswith("6"):
        return f"sh{code}"
    elif code.startswith(("0", "3")):
        return f"sz{code}"
    return code


def _clean_df(df: pd.DataFrame, n_cols: int = 8) -> str:
    """只保留最新 n 个报告期，转成紧凑字符串，控制 token 数量"""
    if df is None or df.empty:
        return "暂无数据"
    # 新浪财报格式：第一列是指标名，后续列是各报告期
    cols = df.columns.tolist()
    keep = cols[:1] + cols[1:n_cols + 1]  # 指标名 + 最近 N 期
    df = df[keep].copy()
    # 过滤全为 0 或全为空的行
    df = df[df.iloc[:, 1:].apply(lambda r: r.replace("--", "").replace("0", "").any(), axis=1)]
    return df.to_string(index=False, max_rows=60)


def _build_system_prompt(stock_name: str, stock_code: str, financial_data: dict, focus: str) -> str:
    focus_block = f"\n\n## 用户特别关注\n{focus}" if focus else ""

    data_block = ""
    for label, key in [
        ("📊 利润表", "income_statement"),
        ("🏦 资产负债表", "balance_sheet"),
        ("💰 现金流量表", "cash_flow"),
        ("📈 主要财务指标", "key_metrics"),
    ]:
        content = financial_data.get(key, "暂无数据")
        data_block += f"\n\n### {label}\n```\n{content}\n```"

    return f"""你是一位专业的A股财务分析师，擅长通过财务报表发现企业经营质量、风险与成长潜力。

## 分析对象
股票：{stock_name}（{stock_code}）
数据范围：近2年（最多8个季度）财务数据{focus_block}

## 财务数据{data_block}

## 分析要求
1. **结构化输出**：分利润表、现金流、资产负债表、主要指标四个维度，再给出综合判断
2. **数据驱动**：引用具体数字和趋势，不泛泛而谈
3. **风险提示**：明确指出异常数据点和潜在风险
4. **简明扼要**：使用 Markdown 表格、列表，便于阅读
5. 如果用户有后续提问，结合已有财务数据和上下文继续深入分析"""


# ── 路由 ──────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "time": datetime.now().isoformat()}


@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    """
    新建分析会话：拉取财报数据 → 第一次 Claude 分析
    返回 session_id 供后续对话使用
    """
    # 1. 获取财报数据
    try:
        financial_data = get_financial_data(req.stock_code)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"数据获取失败: {e}")

    # 2. 构建 system prompt（含全量财报）
    system_prompt = _build_system_prompt(
        req.stock_name, req.stock_code, financial_data, req.focus
    )

    # 3. 发起第一次分析
    first_message = "请对以上财务数据进行全面分析，重点识别亮点与风险。"
    if req.focus:
        first_message += f"\n\n特别注意：{req.focus}"

    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=4096,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": first_message},
            ],
        )
        assistant_reply = response.choices[0].message.content
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI 分析失败: {e}")

    # 4. 保存会话
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        "stock_name": req.stock_name,
        "stock_code": req.stock_code,
        "system_prompt": system_prompt,
        "created_at": datetime.now().isoformat(),
        "messages": [
            {"role": "user", "content": first_message},
            {"role": "assistant", "content": assistant_reply},
        ],
    }

    return {
        "session_id": session_id,
        "stock_name": req.stock_name,
        "stock_code": req.stock_code,
        "reply": assistant_reply,
    }


@app.post("/chat")
def chat(req: ChatRequest):
    """
    在已有会话中继续对话
    """
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在，请重新发起分析")

    # 追加用户消息
    session["messages"].append({"role": "user", "content": req.message})

    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=4096,
            messages=[{"role": "system", "content": session["system_prompt"]}]
            + session["messages"],
        )
        assistant_reply = response.choices[0].message.content
    except Exception as e:
        # 回滚用户消息，避免历史污染
        session["messages"].pop()
        raise HTTPException(status_code=500, detail=f"AI 回复失败: {e}")

    # 追加助手消息
    session["messages"].append({"role": "assistant", "content": assistant_reply})

    return {"reply": assistant_reply, "message_count": len(session["messages"])}


@app.get("/sessions")
def list_sessions():
    """返回所有活跃会话的摘要"""
    return [
        {
            "session_id": sid,
            "stock_name": s["stock_name"],
            "stock_code": s["stock_code"],
            "created_at": s["created_at"],
            "message_count": len(s["messages"]),
        }
        for sid, s in sessions.items()
    ]


@app.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    del sessions[session_id]
    return {"status": "deleted"}
