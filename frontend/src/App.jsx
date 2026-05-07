import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import "./App.css";

const API = "http://localhost:8000";

export default function App() {
  const [stockCode, setStockCode] = useState("");
  const [stockName, setStockName] = useState("");
  const [focus, setFocus] = useState("");
  const [sessionId, setSessionId] = useState(null);
  const [sessionInfo, setSessionInfo] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleAnalyze() {
    if (!stockCode.trim() || !stockName.trim()) {
      setError("请填写股票代码和名称");
      return;
    }
    setError("");
    setLoading(true);
    setMessages([]);
    setSessionId(null);

    try {
      const res = await fetch(`${API}/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          stock_code: stockCode.trim(),
          stock_name: stockName.trim(),
          focus: focus.trim(),
        }),
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "分析失败");
      }
      const data = await res.json();
      setSessionId(data.session_id);
      setSessionInfo({ stock_name: data.stock_name, stock_code: data.stock_code });
      setMessages([{ role: "assistant", content: data.reply }]);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleChat() {
    if (!input.trim() || !sessionId) return;
    const userMsg = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: userMsg }]);
    setLoading(true);

    try {
      const res = await fetch(`${API}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message: userMsg }),
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "对话失败");
      }
      const data = await res.json();
      setMessages((prev) => [...prev, { role: "assistant", content: data.reply }]);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  function handleNewSession() {
    setSessionId(null);
    setSessionInfo(null);
    setMessages([]);
    setInput("");
    setError("");
  }

  return (
    <div className="app">
      {/* ── 顶栏 ── */}
      <header className="topbar">
        <div className="brand">
          <span className="brand-icon">◈</span>
          <span className="brand-name">FinLens</span>
          <span className="brand-sub">财报智析</span>
        </div>
        {sessionInfo && (
          <div className="session-badge">
            <span>{sessionInfo.stock_name}</span>
            <span className="session-code">{sessionInfo.stock_code}</span>
            <button className="new-btn" onClick={handleNewSession}>
              ＋ 新分析
            </button>
          </div>
        )}
      </header>

      {/* ── 主体 ── */}
      <main className="main">
        {/* 分析表单（无会话时显示） */}
        {!sessionId && (
          <div className="form-card">
            <h2 className="form-title">开始分析</h2>
            <p className="form-desc">输入A股股票信息，AI将自动获取近2年财报数据并进行深度分析</p>

            <div className="form-row">
              <div className="field">
                <label>股票代码</label>
                <input
                  value={stockCode}
                  onChange={(e) => setStockCode(e.target.value)}
                  placeholder="如 600519"
                  maxLength={6}
                  onKeyDown={(e) => e.key === "Enter" && handleAnalyze()}
                />
              </div>
              <div className="field">
                <label>股票名称</label>
                <input
                  value={stockName}
                  onChange={(e) => setStockName(e.target.value)}
                  placeholder="如 贵州茅台"
                  onKeyDown={(e) => e.key === "Enter" && handleAnalyze()}
                />
              </div>
            </div>

            <div className="field">
              <label>重点关注（可选）</label>
              <input
                value={focus}
                onChange={(e) => setFocus(e.target.value)}
                placeholder="如：重点关注存货周转率、毛利率变化趋势、经营现金流质量"
              />
            </div>

            {error && <div className="error">{error}</div>}

            <button
              className="analyze-btn"
              onClick={handleAnalyze}
              disabled={loading}
            >
              {loading ? (
                <span className="loading-text">
                  <span className="dot-anim" />
                  正在获取财报数据并分析...
                </span>
              ) : (
                "开始分析 →"
              )}
            </button>

            <div className="hint-row">
              <span>💡 示例：</span>
              {[
                ["600519", "贵州茅台"],
                ["000858", "五粮液"],
                ["300750", "宁德时代"],
              ].map(([code, name]) => (
                <button
                  key={code}
                  className="hint-chip"
                  onClick={() => {
                    setStockCode(code);
                    setStockName(name);
                  }}
                >
                  {name} {code}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* 对话区 */}
        {sessionId && (
          <div className="chat-area">
            <div className="messages">
              {messages.map((msg, i) => (
                <div key={i} className={`msg msg-${msg.role}`}>
                  <div className="msg-label">
                    {msg.role === "assistant" ? "◈ FinLens" : "你"}
                  </div>
                  <div className="msg-content">
                    {msg.role === "assistant" ? (
                      <ReactMarkdown>{msg.content}</ReactMarkdown>
                    ) : (
                      msg.content
                    )}
                  </div>
                </div>
              ))}
              {loading && (
                <div className="msg msg-assistant">
                  <div className="msg-label">◈ FinLens</div>
                  <div className="msg-content typing">
                    <span />
                    <span />
                    <span />
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            {/* 输入栏 */}
            <div className="input-bar">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="继续追问，如：详细分析最近两季度毛利率下滑的原因..."
                rows={2}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleChat();
                  }
                }}
              />
              <button
                className="send-btn"
                onClick={handleChat}
                disabled={loading || !input.trim()}
              >
                发送
              </button>
            </div>
            {error && <div className="error" style={{ margin: "8px 16px" }}>{error}</div>}
          </div>
        )}
      </main>
    </div>
  );
}
