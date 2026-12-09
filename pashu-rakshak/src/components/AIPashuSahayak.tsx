import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Sparkles, Mic, MicOff, Send, X, Bot,
  VolumeX, ShieldAlert, ArrowRight
} from 'lucide-react';
import { useLang } from '../context/LangContext';
import { api } from '../services/api';

interface Message {
  id: string;
  sender: 'ai' | 'user';
  text: string;
  timestamp: string;
  diseaseTag?: string | null;
  urgency?: 'critical' | 'high' | 'normal';
  confidence?: number;
  modelName?: string;
  actionRoute?: string;
  actionLabel?: string;
}

export default function AIPashuSahayak() {
  const navigate = useNavigate();
  const { lang, setLang } = useLang();
  const [isOpen, setIsOpen] = useState(false);
  const [inputText, setInputText] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isThinking, setIsThinking] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const welcomeText = {
      en: "Namaste! I am AI Pashu Sahayak (trained SahayakNLP v2). Speak or type in English, Hindi, or Marathi to describe your animal's symptoms.",
      hi: "नमस्ते! मैं आपका एआई पशु सहायक हूँ। आप बोलकर या लिखकर अपने पशु के लक्षण बता सकते हैं (हिन्दी, मराठी या अंग्रेजी में)।",
      mr: "नमस्कार! मी तुमचा एआय पशु सहाय्यक आहे. तुम्ही बोलून किंवा लिहून तुमच्या जनावराची लक्षणे विचारू शकता."
    };

    setMessages([
      {
        id: 'msg-welcome',
        sender: 'ai',
        text: welcomeText[lang] || welcomeText.en,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }
    ]);
  }, [lang]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isThinking]);

  const handleToggleVoice = () => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Speech recognition is not supported in this browser. Please type your query!');
      return;
    }

    if (isListening) {
      setIsListening(false);
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = lang === 'hi' ? 'hi-IN' : lang === 'mr' ? 'mr-IN' : 'en-IN';

    recognition.onstart = () => setIsListening(true);
    recognition.onend = () => setIsListening(false);
    recognition.onerror = () => setIsListening(false);

    recognition.onresult = (event: any) => {
      const transcript = event.results[0][0].transcript;
      setInputText(transcript);
      void handleProcessQuery(transcript);
    };

    recognition.start();
  };

  const speakResponse = (textToSpeak: string) => {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();

    const cleanText = textToSpeak.replace(/[🚨•✓⚠]/g, '').slice(0, 220);
    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = lang === 'hi' ? 'hi-IN' : lang === 'mr' ? 'mr-IN' : 'en-IN';

    utterance.onstart = () => setIsSpeaking(true);
    utterance.onend = () => setIsSpeaking(false);
    utterance.onerror = () => setIsSpeaking(false);

    window.speechSynthesis.speak(utterance);
  };

  const stopSpeaking = () => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      setIsSpeaking(false);
    }
  };

  const handleProcessQuery = async (query: string) => {
    const text = query.trim();
    if (!text) return;

    const userMsg: Message = {
      id: `usr-${Date.now()}`,
      sender: 'user',
      text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };

    setMessages((prev) => [...prev, userMsg]);
    setInputText('');
    setIsThinking(true);

    try {
      const res = await api.askSahayak(text, lang);
      const protocolHeader =
        lang === 'hi'
          ? '🚨 प्राथमिक उपचार प्रोटोकॉल:'
          : lang === 'mr'
            ? '🚨 तात्काळ प्रथमोपचार:'
            : '🚨 Immediate First-Aid Protocol:';
      const stepsBlock =
        res.firstAidSteps.length > 0
          ? `\n\n${protocolHeader}\n${res.firstAidSteps.map((s, idx) => `${idx + 1}. ${s}`).join('\n')}`
          : '';

      const actionLabels: Record<string, string> = {
        '/records': lang === 'hi' ? 'झुंड रिकॉर्ड खोलें' : lang === 'mr' ? 'कळप नोंदी उघडा' : 'Open Herd Records & MRL',
        '/report': lang === 'hi' ? 'आपातकालीन रिपोर्ट दर्ज करें' : lang === 'mr' ? 'तातडीचा अहवाल नोंदवा' : 'Auto-Fill Triage Report',
      };

      const aiMsg: Message = {
        id: `ai-${Date.now()}`,
        sender: 'ai',
        text: `${res.responseText}${stepsBlock}`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        diseaseTag: res.diseaseTag,
        urgency: res.urgency,
        confidence: res.confidence,
        modelName: res.modelName,
        actionRoute: res.actionRoute || '/report',
        actionLabel: actionLabels[res.actionRoute || '/report'] || 'Launch Triage Form'
      };

      setMessages((prev) => [...prev, aiMsg]);
      speakResponse(res.responseText);
    } finally {
      setIsThinking(false);
    }
  };

  const samplePrompts = [
    { label: 'Cow has mouth blisters & salivation', labelHi: 'गाय के मुंह में छाले और लार', labelMr: 'गायच्या तोंडात फोड आणि लाळ' },
    { label: 'Skin has nodular lumps (LSD suspect)', labelHi: 'त्वचा पर गांठें (लंपी का शक)', labelMr: 'अंगावर गाठी आल्या आहेत (लंपी)' },
    { label: 'Severe stomach bloat & distress', labelHi: 'पेट में गंभीर अफारा / गैस', labelMr: 'पोटात तीव्र गॅस / पोटफुगी' },
    { label: 'Swollen udder with blood in milk', labelHi: 'थन में सूजन और दूध में थक्के', labelMr: 'कासेला सूज व दुधात गुठळ्या' }
  ];

  return (
    <>
      {/* ── Floating Launcher Button ── */}
      <div className="fixed bottom-6 right-6 z-50 flex items-center gap-2">
        {!isOpen && (
          <div className="hidden sm:flex items-center gap-1.5 bg-slate-900/90 text-white text-xs font-bold px-3 py-1.5 rounded-full shadow-lg border border-slate-700 animate-pulse">
            <Sparkles size={13} className="text-emerald-400" />
            <span>AI Sahayak (Voice Ready)</span>
          </div>
        )}

        <button
          onClick={() => {
            if (isOpen && isSpeaking) stopSpeaking();
            setIsOpen(!isOpen);
          }}
          className={`w-14 h-14 rounded-full flex items-center justify-center shadow-2xl transition-all transform active:scale-90 ${
            isOpen
              ? 'bg-slate-800 text-white rotate-90'
              : 'bg-gradient-to-tr from-emerald-600 via-primary-700 to-teal-800 text-white hover:scale-105 ring-4 ring-emerald-400/30'
          }`}
          title="AI Pashu Sahayak"
        >
          {isOpen ? <X size={26} /> : <Bot size={28} className="animate-bounce" />}
        </button>
      </div>

      {/* ── Conversational AI Drawer ── */}
      {isOpen && (
        <div className="fixed bottom-24 right-4 sm:right-6 z-50 w-[95vw] sm:w-[420px] max-h-[82vh] h-[640px] bg-white rounded-3xl shadow-2xl border border-gray-200 flex flex-col overflow-hidden animate-fade-in-up">
          {/* Header */}
          <div className="bg-gradient-to-r from-primary-900 via-primary-800 to-teal-800 p-4 text-white flex items-center justify-between shadow-md">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-2xl bg-white/15 flex items-center justify-center border border-white/20">
                <Bot size={22} className="text-emerald-300" />
              </div>
              <div>
                <h3 className="font-black text-sm flex items-center gap-1.5">
                  AI Pashu Sahayak
                  <span className="bg-emerald-400/20 text-emerald-300 border border-emerald-400/40 text-[9px] px-1.5 py-0.2 rounded font-mono">NLP v2</span>
                </h3>
                <p className="text-[10px] text-primary-200 font-semibold">Trilingual Voice Veterinary Assistant</p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {isSpeaking && (
                <button
                  onClick={stopSpeaking}
                  className="p-1.5 rounded-full bg-red-500/80 hover:bg-red-500 text-white"
                  title="Mute Speech"
                >
                  <VolumeX size={15} />
                </button>
              )}

              <div className="flex bg-black/30 rounded-lg p-0.5 border border-white/20 text-[10px] font-bold">
                {(['en', 'hi', 'mr'] as const).map((code) => (
                  <button
                    key={code}
                    onClick={() => setLang(code)}
                    className={`px-1.5 py-0.5 rounded ${lang === code ? 'bg-emerald-500 text-white' : 'text-gray-300 hover:text-white'}`}
                  >
                    {code.toUpperCase()}
                  </button>
                ))}
              </div>

              <button onClick={() => setIsOpen(false)} className="text-white/70 hover:text-white p-1">
                <X size={18} />
              </button>
            </div>
          </div>

          {/* Chat Messages Body */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-[#f8fafc]">
            {messages.map((msg) => {
              const isAi = msg.sender === 'ai';
              return (
                <div key={msg.id} className={`flex flex-col ${isAi ? 'items-start' : 'items-end'}`}>
                  <div className="flex items-center gap-1.5 mb-1 px-1">
                    {isAi ? (
                      <span className="text-[10px] font-bold text-primary-800 flex items-center gap-1">
                        <Sparkles size={11} className="text-emerald-600" /> AI Sahayak
                        {msg.confidence ? <span className="text-emerald-600 font-mono">({msg.confidence}%)</span> : null}
                      </span>
                    ) : (
                      <span className="text-[10px] font-bold text-gray-500">You</span>
                    )}
                    <span className="text-[9px] text-gray-400">{msg.timestamp}</span>
                  </div>

                  <div
                    className={`p-4 rounded-3xl max-w-[90%] text-xs leading-relaxed shadow-sm whitespace-pre-line ${
                      isAi
                        ? 'bg-white border border-gray-200 text-gray-800 rounded-tl-sm'
                        : 'bg-primary-800 text-white rounded-tr-sm font-medium'
                    }`}
                  >
                    {msg.diseaseTag && (
                      <div className="flex items-center gap-1.5 mb-2 pb-2 border-b border-gray-100">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-black uppercase ${
                            msg.urgency === 'critical'
                              ? 'bg-red-100 text-red-800'
                              : msg.urgency === 'high'
                                ? 'bg-amber-100 text-amber-900'
                                : 'bg-emerald-100 text-emerald-800'
                          }`}
                        >
                          {msg.urgency === 'critical' ? '⚠ CRITICAL SUSPECT' : msg.urgency === 'high' ? 'OBSERVATION' : 'GUIDANCE'}
                        </span>
                        <span className="font-bold text-gray-900 text-xs">{msg.diseaseTag}</span>
                      </div>
                    )}

                    {msg.text}

                    {msg.actionRoute && (
                      <button
                        onClick={() => {
                          setIsOpen(false);
                          navigate(msg.actionRoute!);
                        }}
                        className="mt-3 w-full bg-emerald-500 hover:bg-emerald-600 text-white font-bold py-2 px-3 rounded-xl flex items-center justify-center gap-1.5 shadow-sm transition-all text-xs"
                      >
                        <ShieldAlert size={14} />
                        {msg.actionLabel}
                        <ArrowRight size={14} />
                      </button>
                    )}
                  </div>
                </div>
              );
            })}

            {isThinking && (
              <div className="flex items-center gap-2 text-xs text-gray-500 font-semibold px-2">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-ping" />
                Analyzing symptoms with SahayakNLP...
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Quick Prompt Carousel */}
          <div className="bg-white border-t border-gray-100 p-2 overflow-x-auto flex gap-1.5 hide-scrollbar flex-shrink-0">
            {samplePrompts.map((p, i) => {
              const display = lang === 'hi' ? p.labelHi : lang === 'mr' ? p.labelMr : p.label;
              return (
                <button
                  key={i}
                  onClick={() => void handleProcessQuery(display)}
                  className="bg-gray-100 hover:bg-primary-50 text-gray-700 hover:text-primary-800 text-[11px] font-semibold px-2.5 py-1.5 rounded-full whitespace-nowrap transition-colors border border-gray-200 flex-shrink-0"
                >
                  {display}
                </button>
              );
            })}
          </div>

          {/* Input Bar */}
          <div className="p-3 bg-white border-t border-gray-200 flex items-center gap-2">
            <button
              onClick={handleToggleVoice}
              className={`w-11 h-11 rounded-2xl flex items-center justify-center transition-all flex-shrink-0 ${
                isListening
                  ? 'bg-red-500 text-white animate-pulse ring-4 ring-red-200'
                  : 'bg-primary-50 hover:bg-primary-100 text-primary-800 border border-primary-200'
              }`}
              title={isListening ? 'Listening... Tap to stop' : 'Speak your query'}
            >
              {isListening ? <MicOff size={20} /> : <Mic size={20} />}
            </button>

            <input
              type="text"
              placeholder={
                lang === 'hi'
                  ? 'लक्षण लिखें या बोलें...'
                  : lang === 'mr'
                    ? 'लक्षणे लिहा किंवा बोला...'
                    : 'Type or speak symptoms...'
              }
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void handleProcessQuery(inputText);
              }}
              className="flex-1 bg-gray-100 border border-gray-200 rounded-2xl px-4 py-2.5 text-xs font-semibold text-gray-900 outline-none focus:ring-2 focus:ring-primary-600 focus:bg-white"
            />

            <button
              onClick={() => void handleProcessQuery(inputText)}
              disabled={!inputText.trim() || isThinking}
              className="w-11 h-11 rounded-2xl bg-primary-800 hover:bg-primary-900 disabled:opacity-40 text-white flex items-center justify-center transition-colors flex-shrink-0 shadow-sm"
            >
              <Send size={18} />
            </button>
          </div>
        </div>
      )}
    </>
  );
}
