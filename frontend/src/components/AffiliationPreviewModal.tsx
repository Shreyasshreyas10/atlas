import { Eye, Loader2, Plus, X } from 'lucide-react'
import type { AffiliationPreviewItem } from '../api/college'

interface AffiliationPreviewModalProps {
  isOpen: boolean
  onClose: () => void
  items: AffiliationPreviewItem[]
  isLoading: boolean
  onAddVariant?: (variant: string) => void
}

export function AffiliationPreviewModal({
  isOpen,
  onClose,
  items,
  isLoading,
  onAddVariant,
}: AffiliationPreviewModalProps) {
  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-in fade-in duration-150">
      <div className="relative w-full max-w-2xl rounded-2xl border border-slate-800 bg-slate-900 shadow-2xl overflow-hidden flex flex-col max-h-[85vh]">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 px-6 py-4 bg-slate-950/60">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">
              <Eye className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">Preview Top Raw Affiliation Strings</h3>
              <p className="text-[11px] text-slate-400">
                20 most frequent matching strings from OpenAlex. Inspect to confirm variants or exclude mismatches.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white transition-colors cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Content Body */}
        <div className="p-6 overflow-y-auto space-y-3 flex-1">
          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-12 gap-3 text-slate-400">
              <Loader2 className="h-6 w-6 animate-spin text-indigo-400" />
              <span className="text-xs">Querying OpenAlex works endpoint...</span>
            </div>
          ) : items.length === 0 ? (
            <div className="text-center py-10 text-xs text-slate-500">
              No matching raw affiliation strings found for the specified query.
            </div>
          ) : (
            <div className="rounded-xl border border-slate-800 overflow-hidden">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/80 text-[11px] font-semibold text-slate-400 uppercase tracking-wider border-b border-slate-800">
                  <tr>
                    <th className="py-2.5 px-3 w-10 text-center">#</th>
                    <th className="py-2.5 px-3">Raw Affiliation String</th>
                    <th className="py-2.5 px-3 text-right">Works Count</th>
                    {onAddVariant && <th className="py-2.5 px-3 text-center w-16">Action</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 bg-slate-950/40">
                  {items.map((it, idx) => (
                    <tr key={idx} className="hover:bg-slate-900/60 transition-colors">
                      <td className="py-2.5 px-3 text-center text-slate-500 font-mono text-[11px]">
                        {idx + 1}
                      </td>
                      <td className="py-2.5 px-3 font-medium text-slate-200 break-words leading-relaxed">
                        {it.affiliation}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono font-semibold text-indigo-300 whitespace-nowrap">
                        {it.count.toLocaleString()}
                      </td>
                      {onAddVariant && (
                        <td className="py-2.5 px-3 text-center">
                          <button
                            type="button"
                            onClick={() => onAddVariant(it.affiliation)}
                            title="Add as variant"
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-indigo-600/30 hover:bg-indigo-600 text-indigo-200 hover:text-white text-[10px] font-semibold transition-all cursor-pointer"
                          >
                            <Plus className="h-3 w-3" /> Add
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="border-t border-slate-800 px-6 py-3.5 bg-slate-950/80 flex items-center justify-between text-xs text-slate-400">
          <span>Tip: Add trailing wildcard <code className="text-indigo-300 font-mono">*</code> for name variants (e.g. <code className="text-indigo-300 font-mono">KLE Tech*</code>).</span>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-slate-700 bg-slate-800 hover:bg-slate-700 px-4 py-1.5 text-xs font-semibold text-white transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  )
}
