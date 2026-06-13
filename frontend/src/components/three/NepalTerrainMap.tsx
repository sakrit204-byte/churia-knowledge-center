'use client'

// NepalTerrainMap — lightweight version
// No scroll listeners. No framer-motion style bindings.
// The parent HeroSection already applies parallax to the wrapper div.

export default function NepalTerrainMap() {
  return (
    <div className="nepal-map-wrapper">
      {/* ── Real SVG map ── */}
      <img
        src="/hero.svg"
        alt="Nepal Chure Region"
        className="nepal-map-image"
      />

      {/* ── Churia belt glow — pure CSS, no JS animation ── */}
      <div className="chure-activation-overlay">
        <div className="chure-gradient-flow" />
      </div>
    </div>
  )
}
