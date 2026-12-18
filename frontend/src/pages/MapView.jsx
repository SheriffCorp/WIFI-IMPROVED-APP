import { useEffect, useMemo, useState } from 'react'
import { MapContainer, TileLayer, CircleMarker, Polyline, Popup, useMap } from 'react-leaflet'
import { routerApi } from '../services/api'
import { useRouterStore } from '../store/routerStore'
import AuthImage from '../components/AuthImage'
import { Layers, AlertTriangle } from 'lucide-react'
import 'leaflet/dist/leaflet.css'

const POWER_PALETTE = ['#3b82f6', '#22c55e', '#f97316', '#a855f7', '#06b6d4', '#eab308']
const STATUS_COLOR = { ONLINE: '#22c55e', OFFLINE: '#ef4444', UNKNOWN: '#9ca3af' }

function getPowerColor(source, indexMap) {
  if (!source || source === 'Unknown') return '#6b7280'
  if (!(source in indexMap)) {
    indexMap[source] = POWER_PALETTE[Object.keys(indexMap).length % POWER_PALETTE.length]
  }
  return indexMap[source]
}

function FitBounds({ features, fallbackCenter }) {
  const map = useMap()
  useEffect(() => {
    if (features.length > 0) {
      const latlngs = features.map(f => [f.geometry.coordinates[1], f.geometry.coordinates[0]])
      map.fitBounds(latlngs, { padding: [40, 40] })
    } else if (fallbackCenter) {
      map.setView(fallbackCenter, 14)
    }
  }, [map, features, fallbackCenter])
  return null
}

export default function MapView() {
  const { activeSiteId, sites } = useRouterStore()
  const [geojson, setGeojson] = useState(null)
  const [loadError, setLoadError] = useState(null)
  const [showTopology, setShowTopology] = useState(true)
  const [colorBy, setColorBy] = useState('power')
  const [selected, setSelected] = useState(null)
  const [blastRadius, setBlastRadius] = useState([])

  useEffect(() => {
    setGeojson(null)
    setLoadError(null)
    setSelected(null)
    setBlastRadius([])
    routerApi.geojson(activeSiteId)
      .then(setGeojson)
      .catch(err => setLoadError(err.response?.data?.detail || err.message || 'Failed to load map data'))
  }, [activeSiteId])

  const activeSite = sites.find(s => s.id === activeSiteId)
  const fallbackLat = activeSite?.default_lat ?? 0
  const fallbackLon = activeSite?.default_lon ?? 20
  const fallbackCenter = useMemo(() => [fallbackLat, fallbackLon], [fallbackLat, fallbackLon])

  const features = useMemo(() => geojson?.features || [], [geojson])
  const powerColorMap = {}
  features.forEach(f => getPowerColor(f.properties.power_source, powerColorMap))

  const idToFeature = {}
  features.forEach(f => { idToFeature[f.properties.id] = f })

  const topologyLines = features
    .filter(f => f.properties.upstream_router_id && idToFeature[f.properties.upstream_router_id])
    .map(f => {
      const parent = idToFeature[f.properties.upstream_router_id]
      return [
        [f.geometry.coordinates[1], f.geometry.coordinates[0]],
        [parent.geometry.coordinates[1], parent.geometry.coordinates[0]],
      ]
    })

  const handleSelect = async (f) => {
    setSelected(f)
    setBlastRadius([])
    try {
      const affected = await routerApi.blastRadius(f.properties.id)
      setBlastRadius(affected.map(r => r.id))
    } catch {}
  }

  if (loadError) return <div className="flex items-center justify-center h-full text-red-400">{loadError}</div>
  if (!geojson) return <div className="flex items-center justify-center h-full text-slate-400">Loading map…</div>

  if (features.length === 0) return (
    <div className="flex flex-col items-center justify-center h-full text-slate-400 gap-3">
      <AlertTriangle size={32} className="text-yellow-500" />
      <p>No routers with GPS coordinates yet{activeSite ? ` for ${activeSite.name}` : ''}.</p>
      <p className="text-sm">Add GPS lat/lon to routers in Inventory to see them here.</p>
    </div>
  )

  return (
    <div className="relative h-full flex flex-col">
      {/* Toolbar */}
      <div className="flex gap-3 items-center px-4 py-3 bg-slate-900 border-b border-slate-800 flex-wrap">
        <Layers size={15} className="text-slate-400" />
        <label className="flex items-center gap-2 text-sm cursor-pointer">
          <input type="checkbox" checked={showTopology} onChange={e => setShowTopology(e.target.checked)} />
          Show topology lines
        </label>
        <div className="flex gap-1 ml-auto">
          {['power', 'status'].map(m => (
            <button key={m} onClick={() => setColorBy(m)}
              className={`px-3 py-1 rounded text-xs font-medium ${colorBy === m ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-400'}`}>
              Color by {m}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-3 text-xs text-slate-400 flex-wrap">
          {colorBy === 'power' ? (
            Object.entries(powerColorMap).map(([k, v]) => (
              <span key={k} className="flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full inline-block" style={{ background: v }}/>{k}
              </span>
            ))
          ) : (
            Object.entries(STATUS_COLOR).map(([k, v]) => (
              <span key={k} className="flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full inline-block" style={{ background: v }}/>{k}
              </span>
            ))
          )}
        </div>
      </div>

      {/* Map */}
      <div className="flex-1">
        <MapContainer center={fallbackCenter} zoom={activeSite?.default_lat ? 14 : 3} className="h-full w-full" style={{ background: '#1e293b' }}>
          <TileLayer
            attribution='&copy; OpenStreetMap contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <FitBounds features={features} fallbackCenter={fallbackCenter} />

          {showTopology && topologyLines.map((pos, i) => (
            <Polyline key={i} positions={pos} color="#475569" weight={1.5} dashArray="4 4" opacity={0.7} />
          ))}

          {features.map(f => {
            const p = f.properties
            const color = colorBy === 'power'
              ? getPowerColor(p.power_source, powerColorMap)
              : STATUS_COLOR[p.status] || STATUS_COLOR.UNKNOWN
            const isBlast = blastRadius.includes(p.id)
            const isSelected = selected?.properties?.id === p.id

            return (
              <CircleMarker
                key={p.id}
                center={[f.geometry.coordinates[1], f.geometry.coordinates[0]]}
                radius={isSelected ? 12 : isBlast ? 10 : 7}
                pathOptions={{
                  fillColor: isBlast ? '#ef4444' : color,
                  fillOpacity: 0.9,
                  color: isSelected ? '#fff' : isBlast ? '#fca5a5' : color,
                  weight: isSelected ? 3 : isBlast ? 2 : 1,
                }}
                eventHandlers={{ click: () => handleSelect(f) }}
              >
                <Popup>
                  <div className="text-sm min-w-48">
                    {p.photo_url && <AuthImage src={p.photo_url} alt="router" className="w-full h-28 object-cover rounded mb-2" />}
                    <div className="font-bold text-slate-900">{p.router_name}</div>
                    <div className="text-slate-500 text-xs mb-2">{p.tag_id}{p.site_name ? ` · ${p.site_name}` : ''}</div>
                    <table className="text-xs w-full">
                      <tbody>
                        {[
                          ['Building', p.building],
                          ['Floor/Pole', p.floor_or_pole],
                          ['IP', p.management_ip],
                          ['BSSID', p.bssid_2ghz],
                          ['Power', p.power_source],
                          ['Status', p.status],
                          ['Parent', p.upstream_router_name],
                        ].map(([k, v]) => v ? (
                          <tr key={k}><td className="text-slate-500 pr-2">{k}</td><td className="font-medium">{v}</td></tr>
                        ) : null)}
                      </tbody>
                    </table>
                    {isBlast && <div className="mt-2 text-red-600 font-semibold text-xs">⚠ In blast radius</div>}
                  </div>
                </Popup>
              </CircleMarker>
            )
          })}
        </MapContainer>
      </div>

      {selected && (
        <div className="absolute bottom-6 left-4 bg-slate-900/90 border border-slate-700 rounded-xl p-3 text-sm backdrop-blur max-w-xs z-[400]">
          <div className="font-semibold">{selected.properties.router_name}</div>
          <div className="text-xs text-slate-400 mt-1">
            {blastRadius.length === 0
              ? 'No downstream routers — this is a leaf node.'
              : `⚠ ${blastRadius.length} router${blastRadius.length > 1 ? 's' : ''} go offline if this fails`}
          </div>
          <button className="text-xs text-sky-400 mt-1" onClick={() => { setSelected(null); setBlastRadius([]) }}>Clear</button>
        </div>
      )}
    </div>
  )
}
