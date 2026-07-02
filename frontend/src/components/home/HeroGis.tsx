'use client'

import dynamic from 'next/dynamic'
import Link from 'next/link'
import { MapPin, ArrowRight } from 'lucide-react'

import '../../styles/gis-hero.css'

// deck.gl is client-only + heavy → load it dynamically with a loading screen.
const GisHero = dynamic(() => import('./GisHero'), {
  ssr: false,
  loading: () => (
    <div className="gis-boot">
      <div className="gis-loader-ring" />
      <div className="gis-loader-text">Loading the Chure landscape…</div>
    </div>
  ),
})

export default function HeroGis() {
  return (
    <section className="hero-gis">
      <div className="hero-gis-map">
        <GisHero />
      </div>

      <div className="hero-gis-overlay">
        <div className="hero-gis-content">
          <span className="hero-gis-eyebrow">🇳🇵 Government of Nepal · MoFE</span>
          <h1 className="hero-gis-title">
            Churia
            <br />
            <span>Knowledge Center</span>
          </h1>
          <p className="hero-gis-tagline">
            Explore Nepal&apos;s Chure (Siwalik) landscape in 3D — 26 river systems,
            protected areas and physiographic belts — the living map behind our
            climate &amp; watershed research.
          </p>
          <div className="hero-gis-cta">
            <Link href="/knowledge" className="hero-gis-btn primary">
              Explore Knowledge <ArrowRight size={16} />
            </Link>
            <Link href="/gateway" className="hero-gis-btn ghost">
              Forest Gateway
            </Link>
          </div>
          <div className="hero-gis-hint">
            <MapPin size={14} /> <b>Drag</b> to orbit · <b>hover</b> a river system or region
          </div>
        </div>
      </div>

      <div className="hero-gis-legend">
        <h4>Physiographic Belts</h4>
        <div className="legend-row"><span className="legend-dot" style={{ background: '#ea580c' }} /> Chure / Siwalik</div>
        <div className="legend-row"><span className="legend-dot" style={{ background: '#65a30d' }} /> Terai</div>
        <div className="legend-row"><span className="legend-dot" style={{ background: '#0d9488' }} /> Middle Mountain</div>
        <div className="legend-row"><span className="legend-dot" style={{ background: '#2563eb' }} /> High Mountain</div>
        <div className="legend-row"><span className="legend-dot" style={{ background: '#cbd5e1' }} /> High Himal</div>
        <div className="legend-row" style={{ marginTop: 10 }}><span className="legend-line" style={{ borderColor: '#67e8f9' }} /> 26 River Systems</div>
        <div className="legend-row"><span className="legend-line" style={{ borderColor: '#34d399' }} /> Protected Areas</div>
      </div>
    </section>
  )
}
