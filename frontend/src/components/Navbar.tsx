import { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { RefreshCw, Server, X } from 'lucide-react';
import type { AppView, ConnectionConfig } from '../types/contract';

interface NavbarProps {
  activeView: AppView;
  onSelectView: (view: AppView) => void;
  connectionStatus: 'live' | 'demo' | 'connecting';
  config: ConnectionConfig;
  sessionId: string;
  onUpdateConfig: (next: ConnectionConfig) => void;
  onNewSession: () => void;
}

const NAV_TABS: Array<{ id: AppView; label: string }> = [
  { id: 'overview', label: 'Overview' },
  { id: 'citizen', label: 'Citizen Voice' },
  { id: 'inspector', label: 'Inspector' },
];

export function Navbar({
  activeView,
  onSelectView,
  connectionStatus,
  config,
  sessionId,
  onUpdateConfig,
  onNewSession,
}: NavbarProps) {
  const [popoverOpen, setPopoverOpen] = useState(false);
  const [restInput, setRestInput] = useState(config.restBaseUrl);
  const [wsInput, setWsInput] = useState(config.wsBaseUrl);
  const [offlineToggle, setOfflineToggle] = useState(config.offlineDemoMode);
  const popoverRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setRestInput(config.restBaseUrl);
    setWsInput(config.wsBaseUrl);
    setOfflineToggle(config.offlineDemoMode);
  }, [config]);

  useEffect(() => {
    if (!popoverOpen) return;
    const handleOutside = (e: MouseEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target as Node)) {
        setPopoverOpen(false);
      }
    };
    window.addEventListener('mousedown', handleOutside);
    return () => window.removeEventListener('mousedown', handleOutside);
  }, [popoverOpen]);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    onUpdateConfig({
      restBaseUrl: restInput.trim() || 'http://localhost:8000',
      wsBaseUrl: wsInput.trim() || 'ws://localhost:8000',
      offlineDemoMode: offlineToggle,
    });
    setPopoverOpen(false);
  };

  const isLive = connectionStatus === 'live';

  return (
    <header className="fixed top-4 left-1/2 -translate-x-1/2 z-50 w-[min(96vw,680px)]">
      <div className="flex items-center justify-between gap-1 sm:gap-4 rounded-full backdrop-blur-xl bg-[#09090B]/80 border border-white/10 px-1.5 sm:px-3 py-1.5 shadow-[0_12px_40px_rgba(0,0,0,0.45)]">
        {/* Brand Mark */}
        <button
          type="button"
          onClick={() => onSelectView('overview')}
          className="flex items-center gap-1.5 sm:gap-2 pl-1.5 sm:pl-1.5 pr-0.5 sm:pr-1 py-1 text-[11px] sm:text-sm font-medium tracking-tight text-[#F5F3EE] hover:text-white transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          <motion.span
            aria-hidden="true"
            animate={{ scale: [1, 1.25, 1], opacity: [0.85, 1, 0.85] }}
            transition={{ duration: 3.2, repeat: Infinity, ease: 'easeInOut' }}
            className="hidden sm:inline-block w-2 h-2 rounded-full bg-[#E8622C]"
          />
          <span>VaaniSeva</span>
        </button>

        {/* 3-Tab Segmented Switcher */}
        <nav
          aria-label="Primary sections"
          className="flex items-center gap-0.5 sm:gap-1 rounded-full bg-white/[0.04] p-0.5 border border-white/[0.06]"
        >
          {NAV_TABS.map((tab) => {
            const active = activeView === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => onSelectView(tab.id)}
                className={`relative px-2 sm:px-3.5 py-1.5 text-[11px] sm:text-[13px] font-medium rounded-full transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  active ? 'text-[#F5F3EE]' : 'text-[#9A9892] hover:text-[#F5F3EE]'
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="nav-pill"
                    transition={{ type: 'spring', stiffness: 280, damping: 28 }}
                    className="absolute inset-0 rounded-full bg-[#17171B] border border-white/10"
                  />
                )}
                <span className="relative z-10">{tab.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Compact Status Pill + Connection Popover */}
        <div className="relative shrink-0" ref={popoverRef}>
          <button
            type="button"
            onClick={() => setPopoverOpen((v) => !v)}
            aria-expanded={popoverOpen}
            aria-label="Backend connection settings"
            className="flex items-center gap-1.5 px-2 sm:px-2.5 py-1.5 rounded-full text-[11px] sm:text-xs font-medium bg-white/[0.05] hover:bg-white/[0.09] border border-white/[0.08] text-[#F5F3EE] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <span
              aria-hidden="true"
              className={`w-1.5 h-1.5 rounded-full ${
                isLive ? 'bg-[#22C55E]' : 'bg-[#F59E0B]'
              }`}
            />
            <span>{isLive ? 'Live' : 'Demo'}</span>
          </button>

          <AnimatePresence>
            {popoverOpen && (
              <motion.div
                initial={{ opacity: 0, y: 8, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 6, scale: 0.97 }}
                transition={{ duration: 0.16, ease: [0.16, 1, 0.3, 1] }}
                className="absolute right-0 mt-3 w-80 rounded-2xl bg-[#111114] border border-white/10 p-4 shadow-2xl text-left z-50"
              >
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2 text-xs font-medium text-[#F5F3EE]">
                    <Server className="w-3.5 h-3.5 text-[#E8622C]" />
                    <span>Backend & Session</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setPopoverOpen(false)}
                    aria-label="Close connection settings"
                    className="p-1 text-[#9A9892] hover:text-[#F5F3EE] rounded-md cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>

                <form onSubmit={handleSave} className="space-y-3">
                  <div>
                    <label
                      htmlFor="rest-base-url"
                      className="block text-[11px] text-[#9A9892] mb-1"
                    >
                      REST Base URL
                    </label>
                    <input
                      id="rest-base-url"
                      type="text"
                      value={restInput}
                      onChange={(e) => setRestInput(e.target.value)}
                      className="w-full rounded-lg bg-[#09090B] border border-white/10 px-2.5 py-1.5 text-xs font-mono-tabular text-[#F5F3EE] focus:outline-none focus:border-[#E8622C]"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="ws-base-url"
                      className="block text-[11px] text-[#9A9892] mb-1"
                    >
                      WebSocket Base URL
                    </label>
                    <input
                      id="ws-base-url"
                      type="text"
                      value={wsInput}
                      onChange={(e) => setWsInput(e.target.value)}
                      className="w-full rounded-lg bg-[#09090B] border border-white/10 px-2.5 py-1.5 text-xs font-mono-tabular text-[#F5F3EE] focus:outline-none focus:border-[#E8622C]"
                    />
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <label
                      htmlFor="offline-demo-toggle"
                      className="text-xs text-[#F5F3EE] cursor-pointer"
                    >
                      Offline Demo Simulator
                    </label>
                    <input
                      id="offline-demo-toggle"
                      type="checkbox"
                      checked={offlineToggle}
                      onChange={(e) => setOfflineToggle(e.target.checked)}
                      className="accent-[#E8622C] w-4 h-4 cursor-pointer"
                    />
                  </div>

                  <div className="pt-2 border-t border-white/[0.08] flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-[10px] text-[#9A9892]">Session ID</div>
                      <div className="text-[11px] font-mono-tabular text-[#F5F3EE] truncate">
                        {sessionId}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        onNewSession();
                      }}
                      className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-medium bg-white/[0.06] hover:bg-white/[0.1] text-[#F5F3EE] whitespace-nowrap shrink-0 cursor-pointer"
                    >
                      <RefreshCw className="w-3 h-3" />
                      New UUID
                    </button>
                  </div>

                  <button
                    type="submit"
                    className="w-full py-2 rounded-lg bg-[#E8622C] hover:bg-[#F2723E] text-[#09090B] text-xs font-medium transition-colors cursor-pointer"
                  >
                    Apply & Reconnect
                  </button>
                </form>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </header>
  );
}
