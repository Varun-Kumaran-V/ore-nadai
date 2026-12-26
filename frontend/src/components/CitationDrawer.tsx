import { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { BookOpen, X } from 'lucide-react';
import type { PackDetail } from '../types/contract';
import { VoiceClient } from '../services/voiceClient';

interface CitationDrawerProps {
  open: boolean;
  citationId: string | null;
  activePackId: string | null;
  client: VoiceClient;
  onClose: () => void;
}

export function CitationDrawer({
  open,
  citationId,
  activePackId,
  client,
  onClose,
}: CitationDrawerProps) {
  const [pack, setPack] = useState<PackDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !activePackId) {
      setPack(null);
      setError(null);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    client
      .fetchPackDetail(activePackId)
      .then((data) => {
        if (active) {
          setPack(data);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setPack(null);
          setError(err instanceof Error ? err.message : 'Unable to reach backend for citation details.');
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [open, activePackId, client]);

  const selectedClause =
    citationId && pack?.citations ? pack.citations[citationId] : null;
  const allClauses = pack?.citations ? Object.values(pack.citations) : [];

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm"
          />
          <motion.aside
            role="dialog"
            aria-label="Statutory Citation Drawer"
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', stiffness: 260, damping: 28 }}
            className="fixed right-0 top-0 bottom-0 z-50 w-full max-w-md bg-[#111114] border-l border-white/10 p-6 overflow-y-auto text-[#F5F3EE] shadow-2xl"
          >
            <div className="flex items-center justify-between gap-4 pb-4 border-b border-white/[0.08]">
              <div className="flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-[#E8622C]" />
                <h2 className="text-sm font-medium">Official Statutory Citation</h2>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close citation drawer"
                className="p-1.5 rounded-lg hover:bg-white/[0.07] text-[#9A9892] hover:text-[#F5F3EE] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {loading ? (
              <div className="py-12 text-xs text-[#9A9892]">Loading verified service pack clauses…</div>
            ) : error ? (
              <div className="py-12 text-xs text-[#EF4444]">
                Failed to load citation from backend ({error}).
              </div>
            ) : !pack ? (
              <div className="py-12 text-xs text-[#9A9892]">
                No active service pack selected yet.
              </div>
            ) : (
              <div className="mt-5 space-y-6">
                <div>
                  <div className="text-xs font-mono-tabular text-[#F49342]">
                    {pack.pack_id} · {pack.jurisdiction}
                  </div>
                  <h3 className="mt-1 font-display text-2xl text-[#F5F3EE]">{pack.title}</h3>
                  <p className="mt-1 text-xs text-[#9A9892]">{pack.department}</p>
                </div>

                {selectedClause && (
                  <div className="rounded-xl bg-[#09090B] border border-[#E8622C]/40 p-4 space-y-2">
                    <div className="flex items-center justify-between text-xs font-mono-tabular">
                      <span className="text-[#E8622C]">{selectedClause.citation_id}</span>
                      {selectedClause.effective_date && (
                        <span className="text-[#9A9892]">{selectedClause.effective_date}</span>
                      )}
                    </div>
                    <div className="text-sm font-medium text-[#F5F3EE]">
                      {selectedClause.title}
                    </div>
                    <div className="text-xs text-[#9A9892]">
                      Source: {selectedClause.source_document}
                    </div>
                    <p className="text-sm text-[#F5F3EE]/90 leading-relaxed pt-1">
                      {selectedClause.clause_text}
                    </p>
                  </div>
                )}

                <div className="space-y-3">
                  <div className="text-xs font-medium text-[#9A9892]">
                    All Clauses in {pack.pack_id}
                  </div>
                  {allClauses.map((clause) => (
                    <div
                      key={clause.citation_id}
                      className={`rounded-xl border p-3.5 space-y-1.5 ${
                        clause.citation_id === citationId
                          ? 'bg-white/[0.04] border-[#E8622C]/35'
                          : 'bg-[#09090B] border-white/[0.07]'
                      }`}
                    >
                      <div className="text-[11px] font-mono-tabular text-[#F49342]">
                        {clause.citation_id}
                      </div>
                      <div className="text-xs font-medium text-[#F5F3EE]">{clause.title}</div>
                      <p className="text-xs text-[#9A9892] leading-relaxed">
                        {clause.clause_text}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
