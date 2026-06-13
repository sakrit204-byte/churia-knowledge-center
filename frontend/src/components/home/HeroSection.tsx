'use client'

import { useRef } from 'react'
import { motion, useScroll, useTransform } from 'framer-motion'
import { ArrowDown, Database, BookOpen } from 'lucide-react'
import NepalTerrainMap from '../three/NepalTerrainMap'
import '../../styles/hero.css'

const TICKER_ITEMS = [
  'WATERSHED INTELLIGENCE',
  'CLIMATE RESILIENCE',
  'GCF FP118',
  'CHURIA RESEARCH',
  'FOREST SYSTEMS',
  'RIVER MONITORING',
]

// Duplicate once for seamless loop
const TICKER_DOUBLED = [...TICKER_ITEMS, ...TICKER_ITEMS]

export default function HeroSection() {
  const containerRef = useRef<HTMLDivElement>(null)

  // Single scroll listener shared by all transforms
  const { scrollYProgress } = useScroll({ target: containerRef })

  // Map: subtle vertical drift only — no rotateZ (triggers compositing layer churn)
  const mapY = useTransform(scrollYProgress, [0, 1], ['0%', '8%'])

  // Content: lift + fade
  const contentY = useTransform(scrollYProgress, [0, 1], ['0%', '-6%'])
  const contentOpacity = useTransform(scrollYProgress, [0, 0.65], [1, 0])

  return (
    <section ref={containerRef} className="hero-section">

      {/* ── Map layer ──────────────────────────────────────── */}
      {/*   will-change: transform on the wrapper tells the     */}
      {/*   browser to promote it to its own compositing layer  */}
      <motion.div
        className="hero-map-layer"
        style={{ y: mapY }}
        // rotateZ removed — it forces a full repaint on scroll
      >
        <NepalTerrainMap />
      </motion.div>

      {/* ── Gradient overlay ───────────────────────────────── */}
      <div className="hero-overlay" />

      {/* ── Subtle grid ────────────────────────────────────── */}
      <div className="hero-grid" />

      {/* ── Ticker ─────────────────────────────────────────── */}
      {/*   CSS animation instead of framer-motion animate {}   */}
      <div className="hero-ticker">
        <div className="hero-ticker-track">
          {TICKER_DOUBLED.map((item, i) => (
            <div key={i} className="hero-ticker-item">
              <span className="hero-ticker-dot" />
              {item}
            </div>
          ))}
        </div>
      </div>

      {/* ── Content ────────────────────────────────────────── */}
      <motion.div
        className="hero-content"
        style={{ y: contentY, opacity: contentOpacity }}
      >
        <div className="hero-content-inner">
          <div className="hero-label-row">
            <div className="hero-label">Government of Nepal</div>
            <div className="hero-mini-line" />
            <div className="hero-label-secondary">
              Ministry of Forests and Environment
            </div>
          </div>

          <h1 className="hero-title">
            Nepal's<br />
            <span>Churia</span><br />
            Knowledge<br />
            Center
          </h1>

          <p className="hero-description">
            National environmental knowledge infrastructure integrating
            watershed intelligence, climate resilience research, biodiversity
            systems, terrain monitoring systems, and scientific archival
            records across Nepal's fragile Churia landscape.
          </p>

          <div className="hero-actions">
            <a href="/knowledge" className="hero-primary-btn">
              <Database size={18} />
              Access Repository
            </a>
            <a href="/about" className="hero-secondary-btn">
              <BookOpen size={18} />
              About BRCRN
            </a>
          </div>
        </div>
      </motion.div>

      {/* ── Scroll indicator ───────────────────────────────── */}
      {/*   CSS keyframe instead of framer-motion animate {}    */}
      <div className="hero-scroll">
        <span>Scroll</span>
        <ArrowDown size={16} />
      </div>
    </section>
  )
}
