'use client'

import { useRef } from 'react'

import {
  motion,
  useScroll,
  useTransform,
  useInView,
} from 'framer-motion'

import {
  Mountain,
  Droplets,
  TreePine,
  Wind,
  Globe2,
  ArrowDownRight,
} from 'lucide-react'

import '../../styles/churia-intro.css'

const LANDSCAPE_DATA = [
  {
    icon: Mountain,
    title: 'Young Geological Formation',
    stat: '150–1,500m',
    body:
      'The Churia hills are Nepal’s youngest mountain system, formed from unconsolidated sedimentary deposits highly vulnerable to erosion and ecological instability.',
  },

  {
    icon: Droplets,
    title: 'Hydrological Importance',
    stat: '26 River Systems',
    body:
      'Major river basins originating from the Churia region sustain downstream agriculture, groundwater recharge, and watershed stability across the Terai plains.',
  },

  {
    icon: TreePine,
    title: 'Ecological Corridor',
    stat: '69% Forested',
    body:
      'The landscape acts as a biodiversity bridge between Nepal’s plains and middle hills, supporting forest ecosystems, wildlife movement, and fragile habitats.',
  },

  {
    icon: Wind,
    title: 'Climate Vulnerability',
    stat: 'Extreme Risk',
    body:
      'Erratic rainfall, prolonged droughts, landslides, and sediment transport increasingly threaten ecological resilience and local communities.',
  },
]

const PROGRAMME_TIMELINE = [
  {
    year: '2016',
    text:
      'Green Climate Fund approves Nepal’s large-scale ecosystem resilience initiative.',
  },

  {
    year: '2019',
    text:
      'BRCRN implementation begins across critical Churia watersheds.',
  },

  {
    year: '2021',
    text:
      'Integrated research and publication systems introduced for environmental coordination.',
  },

  {
    year: '2023',
    text:
      'Restoration programmes expanded across additional river corridors.',
  },

  {
    year: '2025',
    text:
      'Public environmental intelligence and monitoring portal launched.',
  },
]

function TerrainBand({
  item,
  index,
}: {
  item: (typeof LANDSCAPE_DATA)[0]
  index: number
}) {
  const ref = useRef<HTMLDivElement>(null)

  const inView = useInView(ref, {
    once: true,
    margin: '-100px',
  })

  const Icon = item.icon

  return (
    <motion.div
      ref={ref}
      initial={{
        opacity: 0,
        y: 60,
      }}
      animate={
        inView
          ? {
              opacity: 1,
              y: 0,
            }
          : {}
      }
      transition={{
        duration: 0.9,
        delay: index * 0.08,
        ease: [0.16, 1, 0.3, 1],
      }}
      className="terrain-band"
    >
      <div className="terrain-band-grid">
        {/* LEFT */}

        <div className="terrain-band-left">
          <div className="terrain-band-icon">
            <Icon size={18} />
          </div>

          <div className="terrain-band-index">
            0{index + 1}
          </div>
        </div>

        {/* CENTER */}

        <div className="terrain-band-content">
          <div className="terrain-band-title">
            {item.title}
          </div>

          <div className="terrain-band-text">
            {item.body}
          </div>
        </div>

        {/* RIGHT */}

        <div className="terrain-band-stat">
          {item.stat}
        </div>
      </div>
    </motion.div>
  )
}

export function ChuriaIntroSection() {
  const sectionRef =
    useRef<HTMLElement>(null)

  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ['start end', 'end start'],
  })

  const bgY = useTransform(
    scrollYProgress,
    [0, 1],
    ['0%', '18%']
  )

  return (
    <section
      ref={sectionRef}
      className="chure-section"
    >
      {/* TERRAIN BACKGROUND */}

      <motion.div
        style={{ y: bgY }}
        className="chure-terrain-bg"
      />

      <div className="chure-noise" />

      {/* CONTENT */}

      <div className="chure-container">
        {/* HERO */}

        <div className="chure-hero-grid">
          {/* LEFT */}

          <motion.div
            initial={{
              opacity: 0,
              y: 40,
            }}
            whileInView={{
              opacity: 1,
              y: 0,
            }}
            viewport={{ once: true }}
            transition={{
              duration: 0.9,
            }}
          >
            <div className="chure-section-tag">
              SECTION 01
            </div>

            <h2 className="chure-heading">
              Understanding the{' '}
              <span>
                Churia Landscape
              </span>
            </h2>
          </motion.div>

          {/* RIGHT */}

          <motion.div
            initial={{
              opacity: 0,
              y: 50,
            }}
            whileInView={{
              opacity: 1,
              y: 0,
            }}
            viewport={{ once: true }}
            transition={{
              duration: 1,
              delay: 0.1,
            }}
            className="chure-intro-panel"
          >
            <p>
              Stretching across Nepal’s
              southern foothills, the Churia
              region forms one of the country’s
              most environmentally sensitive
              landscapes. Its fragile geology,
              forest systems, and river
              corridors directly influence water
              security, biodiversity, climate
              resilience, and downstream
              livelihoods.
            </p>

            <div className="chure-intro-meta">
              <div>
                Ecological Transition Zone
              </div>

              <ArrowDownRight size={18} />
            </div>
          </motion.div>
        </div>

        {/* TERRAIN STRIPS */}

        <div className="terrain-bands">
          {LANDSCAPE_DATA.map(
            (item, index) => (
              <TerrainBand
                key={item.title}
                item={item}
                index={index}
              />
            )
          )}
        </div>

        {/* BOTTOM SECTION */}

        <div className="chure-bottom-grid">
          {/* LEFT */}

          <motion.div
            initial={{
              opacity: 0,
              y: 50,
            }}
            whileInView={{
              opacity: 1,
              y: 0,
            }}
            viewport={{ once: true }}
            transition={{
              duration: 0.9,
            }}
            className="programme-panel"
          >
            <div className="programme-label">
              NATIONAL PROGRAMME
            </div>

            <h3>
              Climate resilience through
              watershed restoration and
              ecological recovery.
            </h3>

            <p>
              BRCRN represents Nepal’s largest
              ecosystem resilience initiative
              integrating scientific research,
              landscape restoration, river basin
              management, and climate adaptation
              strategies across the Churia belt.
            </p>

            <div className="programme-funding">
              <div className="funding-label">
                Total Programme Funding
              </div>

              <div className="funding-value">
                US$ 47.43 Million
              </div>

              <div className="funding-sub">
                Government of Nepal + Green
                Climate Fund
              </div>
            </div>
          </motion.div>

          {/* RIGHT */}

          <div className="timeline-column">
            {PROGRAMME_TIMELINE.map(
              (item, i) => (
                <motion.div
                  key={item.year}
                  initial={{
                    opacity: 0,
                    x: 40,
                  }}
                  whileInView={{
                    opacity: 1,
                    x: 0,
                  }}
                  viewport={{ once: true }}
                  transition={{
                    duration: 0.7,
                    delay: i * 0.08,
                  }}
                  className="timeline-row"
                >
                  <div className="timeline-year">
                    {item.year}
                  </div>

                  <div className="timeline-line" />

                  <div className="timeline-text">
                    {item.text}
                  </div>
                </motion.div>
              )
            )}
          </div>
        </div>
      </div>
    </section>
  )
}