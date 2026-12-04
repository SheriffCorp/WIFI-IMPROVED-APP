import { useEffect, useState } from 'react'
import QRCode from 'qrcode'
import { Printer, X } from 'lucide-react'

export default function LabelSheetModal({ routers, onClose }) {
  const [qrMap, setQrMap] = useState({})

  useEffect(() => {
    let active = true
    Promise.all(
      routers.map(async (r) => {
        const url = `${window.location.origin}/routers/${r.id}`
        const dataUrl = await QRCode.toDataURL(url, { width: 140, margin: 1 })
        return [r.id, dataUrl]
      })
    ).then((pairs) => {
      if (active) setQrMap(Object.fromEntries(pairs))
    })
    return () => { active = false }
  }, [routers])

  return (
    <div className="fixed inset-0 z-50 bg-black/80 flex flex-col p-4 overflow-y-auto print:bg-white print:p-0 print:static">
      <div className="flex items-center justify-between bg-slate-900 border border-slate-700 rounded-xl px-4 py-3 mb-4 print:hidden">
        <div>
          <h2 className="font-bold text-base">Printable QR Asset Labels ({routers.length})</h2>
          <p className="text-xs text-slate-400">Scan any QR sticker to open that router in Inventory</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => window.print()} className="btn-primary flex items-center gap-2 text-xs">
            <Printer size={14} /> Print Labels
          </button>
          <button onClick={onClose} className="btn-secondary flex items-center gap-1 text-xs">
            <X size={14} /> Close
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3 bg-white text-slate-900 p-4 rounded-xl print:p-0 print:rounded-none">
        {routers.map((r) => (
          <div key={r.id} className="border-2 border-slate-800 rounded-lg p-2.5 flex items-center gap-2.5 break-inside-avoid">
            {qrMap[r.id] && <img src={qrMap[r.id]} alt={r.tag_id} className="w-16 h-16 shrink-0" />}
            <div className="min-w-0">
              <div className="text-[10px] font-bold uppercase text-slate-500">{r.site_code || 'NET'}</div>
              <div className="text-sm font-black font-mono leading-tight">{r.tag_id}</div>
              <div className="text-[11px] font-semibold truncate">{r.router_name}</div>
              {r.building && <div className="text-[10px] text-slate-600 truncate">{r.building}</div>}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
