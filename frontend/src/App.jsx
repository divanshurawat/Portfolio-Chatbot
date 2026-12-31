import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Paperclip, Send, X, Plus, Sparkles, FileText } from "lucide-react";

// Update this to your live backend URL when deploying
const API_BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const PROMPT_CHIPS = [
  { title: "Summarize top projects", desc: "3-D Navigation Agent, Ollama RAG, ArenaBoard" },
  { title: "What is his core tech stack?", desc: "Python, C#/.NET, FastAPI, AI/LLM, SQL" },
  { title: "Availability & notice period", desc: "Location, work preference, and target roles" },
];

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [isGenerating, setIsGenerating] = useState(false);

  const fileInputRef = useRef(null);
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isGenerating]);

  const handleTextareaChange = (e) => {
    setInput(e.target.value);
    e.target.style.height = "auto";
    e.target.style.height = Math.min(e.target.scrollHeight, 160) + "px";
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) setSelectedFile(file);
  };

  const clearFile = () => {
    setSelectedFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleNewChat = () => {
    setMessages([]);
    setInput("");
    clearFile();
  };

  const sendMessage = async (overrideText) => {
    if (isGenerating) return;
    const text = (overrideText ?? input).trim();
    const file = selectedFile;
    if (!text && !file) return;

    setIsGenerating(true);
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
    clearFile();

    const userMsg = {
      role: "user",
      content: text,
      fileName: file?.name || null,
    };

    const updatedHistory = [...messages, userMsg];
    setMessages([...updatedHistory, { role: "assistant", content: "" }]);

    try {
      let response;

      if (file) {
        const formData = new FormData();
        formData.append("file", file);
        if (text) formData.append("jd_text", text);

        response = await fetch(`${API_BASE_URL}/api/match-jd`, {
          method: "POST",
          body: formData,
        });
      } else {
        const payload = updatedHistory.map((m) => ({
          role: m.role,
          content: m.content,
        }));

        response = await fetch(`${API_BASE_URL}/api/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ messages: payload }),
        });
      }

      if (!response.ok) {
        const errText = await response.text();
        throw new Error(errText || `Server error (${response.status})`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let fullReply = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        fullReply += decoder.decode(value, { stream: true });
        setMessages((prev) => {
          const next = [...prev];
          next[next.length - 1] = { role: "assistant", content: fullReply };
          return next;
        });
      }
    } catch (err) {
      setMessages((prev) => {
        const next = [...prev];
        next[next.length - 1] = {
          role: "assistant",
          content: `**Error:** ${err.message}`,
        };
        return next;
      });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage();
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="bg-[#0f0f12] text-zinc-100 h-screen flex flex-col font-sans antialiased">
      {/* Header */}
      <header className="border-b border-zinc-800/80 bg-[#0f0f12]/90 backdrop-blur sticky top-0 z-10">
        <div className="max-w-4xl mx-auto px-4 h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center font-semibold text-sm text-white shadow">
              DR
            </div>
            <div>
              <h1 className="text-sm font-semibold leading-tight">Divanshu Rawat</h1>
              <p className="text-[11px] text-zinc-400 leading-tight">AI Recruiter Assistant</p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <a
              href="https://github.com/divanshurawat"
              target="_blank"
              rel="noreferrer"
              className="hidden sm:inline-flex px-2.5 py-1.5 rounded-lg border border-zinc-800 hover:bg-zinc-800 text-zinc-300 transition"
            >
              GitHub
            </a>
            <a
              href="https://linkedin.com/in/divanshu-rawat-987995229"
              target="_blank"
              rel="noreferrer"
              className="hidden sm:inline-flex px-2.5 py-1.5 rounded-lg border border-zinc-800 hover:bg-zinc-800 text-zinc-300 transition"
            >
              LinkedIn
            </a>
            <a
              href="mailto:divanshurawat64@gmail.com"
              className="hidden sm:inline-flex px-2.5 py-1.5 rounded-lg border border-zinc-800 hover:bg-zinc-800 text-zinc-300 transition"
            >
              Email
            </a>
            <a
              href="https://drive.google.com/uc?export=download&id=1B3QmIgu2mzjemaJR8BIuJXFbOWAH-Gh5"
              target="_blank"
              rel="noreferrer"
              download="Divanshu_Rawat_Resume.pdf"
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-blue-600/20 border border-blue-500/40 hover:bg-blue-600/30 text-blue-200 font-medium transition"
            >
              <FileText className="w-3.5 h-3.5" /> Resume
            </a>
            <button
              onClick={handleNewChat}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-100 font-medium transition cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" /> New Chat
            </button>
          </div>
        </div>
      </header>

      {/* Main Chat Area */}
      <main className="flex-1 overflow-y-auto px-4 py-6">
        <div className="max-w-3xl mx-auto flex flex-col gap-6">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center justify-center text-center py-12 sm:py-20">
              <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-blue-500/20 to-indigo-500/20 border border-blue-500/30 flex items-center justify-center mb-4">
                <Sparkles className="w-6 h-6 text-blue-400" />
              </div>
              <h2 className="text-2xl sm:text-3xl font-semibold text-zinc-100 mb-2">
                Ask about Divanshu&apos;s experience
              </h2>
              <p className="text-sm text-zinc-400 max-w-lg mb-8">
                Ask any question about skills, projects, or availability — or paste / upload a Job Description (PDF, JPEG, PNG) to check how well his profile matches.
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full max-w-xl text-left">
                {PROMPT_CHIPS.map((chip) => (
                  <button
                    key={chip.title}
                    onClick={() => sendMessage(chip.title)}
                    className="p-3.5 rounded-xl border border-zinc-800 bg-zinc-900/60 hover:bg-zinc-800/80 transition text-sm text-zinc-200 cursor-pointer"
                  >
                    <div className="font-medium mb-0.5">{chip.title}</div>
                    <div className="text-xs text-zinc-400">{chip.desc}</div>
                  </button>
                ))}
                <button
                  onClick={() => fileInputRef.current?.click()}
                  className="p-3.5 rounded-xl border border-blue-500/30 bg-blue-500/10 hover:bg-blue-500/20 transition text-sm text-blue-200 cursor-pointer"
                >
                  <div className="font-medium mb-0.5">Upload a JD to check fit</div>
                  <div className="text-xs text-blue-300/80">Attach PDF, JPEG, or PNG screenshot</div>
                </button>
              </div>
            </div>
          ) : (
            messages.map((msg, idx) =>
              msg.role === "user" ? (
                <div key={idx} className="flex justify-end">
                  <div className="max-w-[85%] rounded-2xl bg-zinc-800 text-zinc-100 px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap">
                    {msg.fileName && (
                      <div className="flex items-center gap-1.5 text-xs text-blue-300 mb-1">
                        <FileText className="w-3.5 h-3.5" /> {msg.fileName}
                      </div>
                    )}
                    {msg.content}
                  </div>
                </div>
              ) : (
                <div key={idx} className="flex justify-start gap-3">
                  <div className="w-7 h-7 rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center text-[11px] font-semibold text-white shrink-0 mt-0.5">
                    DR
                  </div>
                  <div className="flex-1 text-sm text-zinc-200 prose-ai min-w-0">
                    {msg.content ? (
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {msg.content}
                      </ReactMarkdown>
                    ) : (
                      <div className="flex gap-1.5 py-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-zinc-400 animate-bounce" />
                        <span className="w-1.5 h-1.5 rounded-full bg-zinc-400 animate-bounce [animation-delay:0.15s]" />
                        <span className="w-1.5 h-1.5 rounded-full bg-zinc-400 animate-bounce [animation-delay:0.3s]" />
                      </div>
                    )}
                  </div>
                </div>
              )
            )
          )}
          <div ref={bottomRef} />
        </div>
      </main>

      {/* Sticky Input Bar */}
      <footer className="bg-gradient-to-t from-[#0f0f12] via-[#0f0f12] to-transparent pt-2 pb-4 px-4">
        <div className="max-w-3xl mx-auto">
          {selectedFile && (
            <div className="mb-2 flex items-center gap-2 bg-zinc-800/90 border border-zinc-700 rounded-lg px-3 py-1.5 w-fit text-xs text-zinc-200">
              <FileText className="w-4 h-4 text-blue-400 shrink-0" />
              <span className="truncate max-w-[220px]">{selectedFile.name}</span>
              <button
                type="button"
                onClick={clearFile}
                className="text-zinc-400 hover:text-zinc-100 ml-1 cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="relative flex items-end gap-2 bg-zinc-900 border border-zinc-700/80 focus-within:border-blue-500/70 rounded-2xl p-2 shadow-lg transition"
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,image/jpeg,image/png"
              onChange={handleFileChange}
              className="hidden"
            />

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              title="Attach JD (PDF, JPEG, PNG)"
              className="p-2 rounded-xl text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 transition shrink-0 cursor-pointer"
            >
              <Paperclip className="w-5 h-5" />
            </button>

            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={handleTextareaChange}
              onKeyDown={handleKeyDown}
              placeholder="Ask about Divanshu or paste a Job Description..."
              className="flex-1 bg-transparent text-sm text-zinc-100 placeholder-zinc-500 resize-none outline-none py-2 px-1 max-h-40 overflow-y-auto"
            />

            <button
              type="submit"
              disabled={isGenerating || (!input.trim() && !selectedFile)}
              className="p-2 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:bg-zinc-700 disabled:text-zinc-500 text-white transition shrink-0 cursor-pointer"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>

          <p className="text-[11px] text-zinc-500 text-center mt-2">
            Answers are grounded in Divanshu&apos;s profile. Attach a PDF/JPEG/PNG or paste text to run a JD match.
          </p>
        </div>
      </footer>
    </div>
  );
}