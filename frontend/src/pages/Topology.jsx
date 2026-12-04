import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useRouterStore } from '../store/routerStore'
import { GitBranch, Zap } from 'lucide-react'

function TreeNode({ node, childrenMap, depth = 0 }) {
  const children = childrenMap[node.id] || []
  return (
    <div className={depth > 0 ? 'ml-6 pl-4 border-l border-slate-800 mt-2' : 'mt-2'}>
      <Link to={`/routers/${node.id}`}
        className="inline-flex items-center gap-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 rounded-lg px-3 py-1.5 text-xs transition-colors">
        <span className={`w-2 h-2 rounded-full ${node.status === 'ONLINE' ? 'bg-green-400' : node.status === 'OFFLINE' ? 'bg-red-500' : 'bg-slate-500'}`} />
        <span className="font-mono text-sky-400">{node.tag_id}</span>
        <span className="font-medium text-slate-200">{node.router_name}</span>
        {node.building && <span className="text-slate-500">({node.building})</span>}
        {children.length > 0 && (
          <span className="bg-slate-800 text-slate-300 px-1.5 py-0.5 rounded text-[10px]">{children.length} child</span>
        )}
      </Link>
      {children.map(ch => (
        <TreeNode key={ch.id} node={ch} childrenMap={childrenMap} depth={depth + 1} />
      ))}
    </div>
  )
}

export default function Topology() {
  const { routers, fetchRouters, activeSiteId } = useRouterStore()
  const [mode, setMode] = useState('data') // 'data' | 'power'

  useEffect(() => { fetchRouters() }, [activeSiteId])

  const routerIds = new Set(routers.map(r => r.id))
  const childrenMap = {}
  const roots = []

  routers.forEach(r => {
    if (r.upstream_router_id && routerIds.has(r.upstream_router_id)) {
      childrenMap[r.upstream_router_id] = childrenMap[r.upstream_router_id] || []
      childrenMap[r.upstream_router_id].push(r)
    } else {
      roots.push(r)
    }
  })

  const powerGroups = {}
  routers.forEach(r => {
    const key = r.power_source || 'Unknown'
    powerGroups[key] = powerGroups[key] || []
    powerGroups[key].push(r)
  })
  Object.values(powerGroups).forEach(list =>
    list.sort((a, b) => (a.power_chain_order ?? 999) - (b.power_chain_order ?? 999))
  )

  return (
    <div className="p-4 md:p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <GitBranch size={20} className="text-sky-400" /> Network Topology &amp; Power Chains
          </h1>
          <p className="text-sm text-slate-400">Trace upstream data dependencies and electrical power chains</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setMode('data')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 ${mode === 'data' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-400'}`}>
            <GitBranch size={13} /> Data Chains
          </button>
          <button onClick={() => setMode('power')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 ${mode === 'power' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-400'}`}>
            <Zap size={13} /> Power Chains
          </button>
        </div>
      </div>

      {routers.length === 0 ? (
        <div className="card text-center py-10 text-slate-500 text-sm">No routers to display.</div>
      ) : mode === 'data' ? (
        <div className="card overflow-x-auto">
          {roots.map(root => <TreeNode key={root.id} node={root} childrenMap={childrenMap} />)}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Object.entries(powerGroups).map(([src, list]) => (
            <div key={src} className="card space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-bold text-sm flex items-center gap-1.5">
                  <Zap size={14} className="text-amber-400" /> {src}
                </h2>
                <span className="text-xs text-slate-400">{list.length} router(s)</span>
              </div>
              <div className="space-y-1.5">
                {list.map((r, idx) => (
                  <Link key={r.id} to={`/routers/${r.id}`}
                    className="flex items-center justify-between bg-slate-950/60 hover:bg-slate-800 rounded-lg px-3 py-2 text-xs">
                    <span>
                      <span className="text-slate-500 mr-2">#{r.power_chain_order ?? idx + 1}</span>
                      <span className="font-mono text-sky-400 mr-1.5">{r.tag_id}</span>
                      <span>{r.router_name}</span>
                    </span>
                    <span className={`w-2 h-2 rounded-full ${r.status === 'ONLINE' ? 'bg-green-400' : r.status === 'OFFLINE' ? 'bg-red-500' : 'bg-slate-500'}`} />
                  </Link>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
