import { useState } from 'react';
import { Bot, FileText, Send, Sparkles, X } from 'lucide-react';
import { askBriefingCopilot, getBriefingPdfUrl } from '../api/client';

const QUICK_PROMPTS = [
  'Why is BLR-COK surging?',
  'Summarize 7-day inflation risk',
  'How closely do we match DGCA?',
];

export default function BriefingCopilotDrawer({ isOpen, onClose }) {
  const [question, setQuestion] = useState('');
  const [isAsking, setIsAsking] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [responseData, setResponseData] = useState(null);
  const [askedPrompt, setAskedPrompt] = useState('');

  if (!isOpen) return null;

  async function submitQuestion(textToAsk) {
    const clean = textToAsk.trim();
    if (clean.length < 2 || isAsking) return;
    setIsAsking(true);
    setErrorMsg('');
    setAskedPrompt(clean);
    try {
      const res = await askBriefingCopilot(clean);
      setResponseData(res);
      setQuestion('');
    } catch (err) {
      setErrorMsg(err.message || 'Failed to reach AI Analyst endpoint');
    } finally {
      setIsAsking(false);
    }
  }

  function handleFormSubmit(e) {
    e.preventDefault();
    submitQuestion(question);
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#181a1f]/30 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="copilot-title"
    >
      <div className="flex h-full w-full max-w-xl flex-col justify-between overflow-y-auto border-l border-[#e2e5ea] bg-[#faf9f7] p-6 shadow-2xl">
        <div>
          {/* Header */}
          <div className="flex items-center justify-between border-b border-[#e2e5ea] pb-4">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0067d9] text-white">
                <Sparkles className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h2 id="copilot-title" className="text-lg font-bold text-[#181a1f]">
                  MoSPI AI Policy Analyst
                </h2>
                <p className="text-xs text-[#555c68]">
                  Strictly grounded in live SQLite CPI, anomaly &amp; DGCA back-test metrics
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close AI analyst drawer"
              className="rounded-full border border-[#e2e5ea] bg-white p-2 text-[#555c68] hover:text-[#181a1f]"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Quick-ask chips */}
          <div className="mt-5">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#555c68]">
              Quick Policy Prompts
            </p>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  disabled={isAsking}
                  onClick={() => submitQuestion(prompt)}
                  className="rounded-full border border-[#0067d9]/30 bg-white px-3 py-1.5 text-xs font-semibold text-[#0052b3] transition hover:bg-[#eff6ff] disabled:opacity-60"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>

          {/* Chat Input Form */}
          <form onSubmit={handleFormSubmit} className="mt-4 flex items-center gap-2">
            <input
              type="text"
              aria-label="Ask the MoSPI AI Policy Analyst"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about route surges, DGCA alignment, or CPI deltas..."
              className="flex-1 rounded-full border border-[#757d8a]/50 bg-white px-4 py-2 text-xs text-[#181a1f] placeholder:text-[#555c68] focus:outline-none"
            />
            <button
              type="submit"
              disabled={isAsking || question.trim().length < 2}
              className="inline-flex items-center gap-1.5 rounded-full bg-[#0067d9] px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-[#0052b3] disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" aria-hidden="true" />
              {isAsking ? 'Analyzing...' : 'Ask'}
            </button>
          </form>

          {errorMsg && (
            <div className="mt-4 rounded-xl border border-[#b8143a]/30 bg-[#fff1f2] p-3 text-xs text-[#b8143a]" role="alert">
              {errorMsg}
            </div>
          )}

          {/* Grounded Response Card */}
          {responseData && (
            <article
              data-testid="copilot-response-card"
              className="glass-card mt-5 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#e2e5ea] pb-2.5">
                <div className="flex items-center gap-2 text-xs font-semibold text-[#181a1f]">
                  <Bot className="h-4 w-4 text-[#0052b3]" aria-hidden="true" />
                  <span>{askedPrompt}</span>
                </div>
                <span
                  data-testid="copilot-engine-badge"
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                    responseData.engine === 'ollama'
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                      : 'bg-[#eff6ff] text-[#0052b3] border border-[#0067d9]/20'
                  }`}
                >
                  {responseData.engine === 'ollama' ? 'Ollama Local' : 'Grounded Engine'}
                </span>
              </div>

              <p data-testid="copilot-answer-text" className="mt-3 text-sm leading-relaxed text-[#181a1f]">
                {responseData.answer}
              </p>

              {responseData.citations?.length > 0 && (
                <div className="mt-4 border-t border-[#e2e5ea] pt-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-[#555c68]">
                    Verified SQLite Citations
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5" data-testid="copilot-citations">
                    {responseData.citations.map((pill) => (
                      <span
                        key={pill}
                        className="rounded-full border border-[#e2e5ea] bg-white px-2.5 py-0.5 text-[11px] font-semibold text-[#181a1f] tabular-nums"
                      >
                        {pill}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </article>
          )}
        </div>

        {/* Footer: 1-Page Briefing PDF CTA */}
        <div className="mt-6 border-t border-[#e2e5ea] pt-4">
          <a
            href={getBriefingPdfUrl()}
            download="vayuindex-mospi-briefing.pdf"
            className="flex w-full items-center justify-center gap-2 rounded-full bg-[#181a1f] px-4 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#32363e]"
          >
            <FileText className="h-4 w-4" aria-hidden="true" />
            Download 1-Page Briefing PDF
          </a>
        </div>
      </div>
    </div>
  );
}
