'use client'

// Interactive 3D relief of Nepal built from the Project Area GIS data.
// - Physiographic regions extruded (the Chure / Siwalik belt glows).
// - The 26 river systems + network + protected areas + district HQs.
// - Live altitude readout (real SRTM elevation) + distance to the Main
//   Frontal Thrust fault line (toggleable). Fly-in reveal, drag to explore.

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import DeckGL from '@deck.gl/react'
import { MapView, FlyToInterpolator, AmbientLight, DirectionalLight, LightingEffect } from '@deck.gl/core'
import { GeoJsonLayer, ScatterplotLayer } from '@deck.gl/layers'
import { Mountain, Waypoints } from 'lucide-react'

import '../../styles/gis-hero.css'

const REGION_ELEV: Record<string, number> = {
  Terai: 4000, Siwalik: 16000, 'Middle Mountain': 38000, 'High Mountain': 66000, 'High Himal': 100000,
}
const REGION_COLOR: Record<string, [number, number, number]> = {
  Terai: [132, 204, 22],          // vivid lime
  Siwalik: [249, 115, 22],        // Chure — bright orange
  'Middle Mountain': [20, 184, 166], // teal
  'High Mountain': [56, 132, 255],   // bright blue
  'High Himal': [196, 210, 236],     // snow steel
}

const TARGET = { longitude: 84.6, latitude: 28.2, zoom: 5.25, pitch: 52, bearing: -14 }
const START = { ...TARGET, zoom: 4.1, pitch: 0, bearing: 0 }

// Approximate trace of the Main Frontal Thrust (Himalayan front / base of Chure).
const FAULT_COORDS: [number, number][] = [
  [80.30, 28.72], [80.95, 28.55], [81.6, 28.35], [82.3, 28.10], [83.0, 27.88],
  [83.7, 27.66], [84.35, 27.48], [85.0, 27.30], [85.65, 27.15], [86.3, 26.98],
  [86.95, 26.80], [87.55, 26.62], [88.15, 26.48],
]
const FAULT_GEOJSON = {
  type: 'FeatureCollection',
  features: [{ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: FAULT_COORDS } }],
}

const lighting = new LightingEffect({
  ambient: new AmbientLight({ color: [255, 255, 255], intensity: 0.85 }),
  sun: new DirectionalLight({ color: [255, 250, 240], intensity: 1.3, direction: [-1, -2.2, -1.4] }),
})
const EFFECTS = [lighting] // stable reference so deck doesn't re-init each render

function hsl(h: number, s: number, l: number): [number, number, number] {
  s /= 100; l /= 100
  const k = (n: number) => (n + h / 30) % 12
  const a = s * Math.min(l, 1 - l)
  const f = (n: number) => l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)))
  return [Math.round(255 * f(0)), Math.round(255 * f(8)), Math.round(255 * f(4))]
}

// Distance (km) from a lat/lon to the fault polyline (local planar approx).
function distToFault(lat: number, lon: number): number {
  const latKm = 111, k = Math.cos((lat * Math.PI) / 180)
  const px = lon * k * latKm, py = lat * latKm
  let min = Infinity
  for (let i = 0; i < FAULT_COORDS.length - 1; i++) {
    const [alon, alat] = FAULT_COORDS[i], [blon, blat] = FAULT_COORDS[i + 1]
    const ax = alon * k * latKm, ay = alat * latKm, bx = blon * k * latKm, by = blat * latKm
    const dx = bx - ax, dy = by - ay
    const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy || 1)))
    const cx = ax + t * dx, cy = ay + t * dy
    const d = Math.hypot(px - cx, py - cy)
    if (d < min) min = d
  }
  return min
}

type Data = Record<string, any>

export default function GisHero() {
  const [d, setD] = useState<Data | null>(null)
  const [view, setView] = useState<any>({ ...START, transitionDuration: 0 })
  const [showFault, setShowFault] = useState(false)
  const [cursor, setCursor] = useState<{ lat: number; lon: number } | null>(null)
  const [elev, setElev] = useState<number | null>(null)
  const timer = useRef<any>(null)
  const abort = useRef<AbortController | null>(null)
  const deckRef = useRef<any>(null)

  // deck.gl pauses its render loop when the canvas scrolls out of view and does
  // not always repaint on return — force a redraw whenever the hero re-enters
  // the viewport (and on resize/focus), so the map never goes blank.
  useEffect(() => {
    const redraw = () => {
      try { deckRef.current?.deck?.redraw?.('visible') } catch { /* noop */ }
    }
    const el = document.querySelector('.gis-canvas')
    let io: IntersectionObserver | null = null
    if (el) {
      io = new IntersectionObserver(
        (entries) => { if (entries.some((e) => e.isIntersecting)) requestAnimationFrame(redraw) },
        { threshold: 0.02 },
      )
      io.observe(el)
    }
    window.addEventListener('resize', redraw)
    window.addEventListener('focus', redraw)
    document.addEventListener('visibilitychange', redraw)
    return () => {
      io?.disconnect()
      window.removeEventListener('resize', redraw)
      window.removeEventListener('focus', redraw)
      document.removeEventListener('visibilitychange', redraw)
    }
  }, [])

  useEffect(() => {
    const files = ['nepal', 'physiographic', 'river_systems', 'river_network', 'protected', 'district_hq']
    let alive = true
    Promise.all(files.map((f) => fetch(`/gis/${f}.geojson`).then((r) => r.json()).catch(() => null)))
      .then(([nepal, physio, rivers, network, prot, hq]) => {
        if (!alive) return
        const feats = rivers?.features ?? []
        feats.forEach((f: any, i: number) => {
          f.properties._color = hsl((i * (360 / feats.length) + 8) % 360, 78, 58)
          f.properties._idx = i + 1
          f.properties._total = feats.length
        })
        setD({ nepal, physio, rivers, network, prot, hq })
        setView({ ...TARGET, transitionDuration: 2800, transitionInterpolator: new FlyToInterpolator() })
      })
    return () => { alive = false }
  }, [])

  // Debounced real-elevation lookup for wherever the cursor points.
  useEffect(() => {
    if (!cursor) return
    if (timer.current) clearTimeout(timer.current)
    timer.current = setTimeout(async () => {
      try {
        abort.current?.abort()
        abort.current = new AbortController()
        const r = await fetch(
          `https://api.open-meteo.com/v1/elevation?latitude=${cursor.lat.toFixed(4)}&longitude=${cursor.lon.toFixed(4)}`,
          { signal: abort.current.signal },
        )
        const j = await r.json()
        setElev(Array.isArray(j?.elevation) ? j.elevation[0] : null)
      } catch { /* aborted / offline */ }
    }, 220)
    return () => { if (timer.current) clearTimeout(timer.current) }
  }, [cursor])

  const layers = useMemo(() => {
    if (!d) return []
    return [
      d.nepal && new GeoJsonLayer({ id: 'nepal', data: d.nepal, stroked: true, filled: false, getLineColor: [90, 120, 175, 150], lineWidthMinPixels: 1 }),
      d.physio && new GeoJsonLayer({
        id: 'physio', data: d.physio, extruded: true,
        getElevation: (f: any) => REGION_ELEV[f.properties.REGION] ?? 4000,
        getFillColor: (f: any) => { const c = REGION_COLOR[f.properties.REGION] ?? [120, 130, 150]; return [c[0], c[1], c[2], f.properties.REGION === 'Siwalik' ? 250 : 210] },
        material: { ambient: 0.5, diffuse: 0.75, shininess: 60, specularColor: [120, 130, 160] },
        pickable: true, autoHighlight: true, highlightColor: [255, 255, 255, 55],
      }),
      d.network && new GeoJsonLayer({ id: 'network', data: d.network, stroked: true, filled: false, getLineColor: [37, 130, 220, 150], lineWidthMinPixels: 0.4, parameters: { depthTest: false } }),
      d.prot && new GeoJsonLayer({ id: 'prot', data: d.prot, stroked: true, filled: false, getLineColor: [16, 185, 129, 200], lineWidthMinPixels: 0.9, pickable: true, parameters: { depthTest: false } }),
      showFault && new GeoJsonLayer({
        id: 'fault', data: FAULT_GEOJSON as any, stroked: true, filled: false,
        getLineColor: [220, 20, 60, 235], lineWidthMinPixels: 2.5,
        parameters: { depthTest: false },
      }),
      d.hq && new ScatterplotLayer({ id: 'hq', data: d.hq.features, getPosition: (f: any) => f.geometry.coordinates, getFillColor: [255, 255, 255, 230], stroked: true, getLineColor: [26, 79, 158, 255], lineWidthMinPixels: 0.6, getRadius: 3000, radiusMinPixels: 1.5, radiusMaxPixels: 3.5, pickable: true, parameters: { depthTest: false } }),
      d.rivers && new GeoJsonLayer({
        id: 'rivers', data: d.rivers, stroked: true, filled: true,
        getFillColor: (f: any) => { const c = f.properties._color ?? [34, 211, 238]; return [c[0], c[1], c[2], 185] },
        getLineColor: [255, 255, 255, 210], lineWidthMinPixels: 1, lineWidthMaxPixels: 2,
        pickable: true, autoHighlight: true, highlightColor: [255, 255, 255, 140], parameters: { depthTest: false },
      }),
    ].filter(Boolean)
  }, [d, showFault])

  const tipStyle = {
    background: 'rgba(9,26,53,0.95)', color: '#eaf2ff', borderRadius: '10px',
    padding: '9px 12px', fontSize: '12px', fontWeight: '600', border: '1px solid rgba(120,180,255,0.35)',
    boxShadow: '0 8px 24px rgba(0,0,0,0.4)',
  }
  const getTooltip = ({ object }: any) => {
    if (!object) return null
    const p = object.properties || {}
    if (p.watershed_) {
      const area = Math.round(p.area_Sqkm || 0).toLocaleString()
      const c = p._color ?? [103, 232, 249]
      return {
        html:
          `<div style="display:flex;align-items:center;gap:7px"><span style="width:10px;height:10px;border-radius:3px;background:rgb(${c[0]},${c[1]},${c[2]})"></span><span style="font-weight:800;font-size:13.5px">${p.watershed_}</span></div>` +
          `<div style="opacity:.75;font-size:11px;margin-top:4px">River System ${p._idx || '?'} of ${p._total || 26} · Chure Region</div>` +
          `<div style="font-size:11.5px;margin-top:3px;color:#7dd3fc">${area} km² watershed area</div>`,
        style: tipStyle,
      }
    }
    const text = p.REGION ? `${p.REGION}${p.CLIMATE ? ' · ' + p.CLIMATE : ''}` : p.HD_Quarter ? `${p.HD_Quarter} · ${p.District || ''}` : p.PAS_NAME || p.NAME || ''
    return text ? { text, style: tipStyle } : null
  }

  const onHover = useCallback((info: any) => {
    if (info?.coordinate) setCursor({ lon: info.coordinate[0], lat: info.coordinate[1] })
  }, [])

  const faultKm = cursor ? distToFault(cursor.lat, cursor.lon) : null

  return (
    <div className="gis-canvas">
      <DeckGL
        ref={deckRef}
        views={new MapView({ repeat: false })}
        initialViewState={view}
        controller={{ dragRotate: true, touchRotate: true }}
        layers={layers as any}
        effects={EFFECTS}
        getTooltip={getTooltip as any}
        onHover={onHover}
        getCursor={({ isDragging }: any) => (isDragging ? 'grabbing' : 'crosshair')}
        style={{ position: 'absolute', width: '100%', height: '100%' }}
      />

      {/* Fault-line toggle */}
      <button className={`gis-fault-toggle ${showFault ? 'on' : ''}`} onClick={() => setShowFault((v) => !v)}>
        <Waypoints size={14} /> Fault line {showFault ? 'on' : 'off'}
      </button>

      {/* Live altitude + fault distance readout */}
      {cursor && (
        <div className="gis-readout">
          <div className="gis-readout-row">
            <Mountain size={14} />
            <span>Altitude</span>
            <b>{elev != null ? `${Math.round(elev).toLocaleString()} m` : '…'}</b>
          </div>
          <div className="gis-readout-row">
            <Waypoints size={14} />
            <span>To fault (MFT)</span>
            <b>{faultKm != null ? `${faultKm.toFixed(faultKm < 10 ? 1 : 0)} km` : '—'}</b>
          </div>
          <div className="gis-readout-coord">{cursor.lat.toFixed(3)}°N, {cursor.lon.toFixed(3)}°E</div>
        </div>
      )}

      {!d && (
        <div className="gis-loading">
          <div className="gis-loader-ring" />
          <div className="gis-loader-text">Mapping the Chure landscape…</div>
        </div>
      )}
    </div>
  )
}
