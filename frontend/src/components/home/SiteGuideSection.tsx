'use client'

import Link from 'next/link'

import {
  motion,
} from 'framer-motion'

import {
  Search,
  Upload,
  ClipboardCheck,
  BookOpen,
  ArrowUpRight,
  ShieldCheck,
  Database,
  Globe2,
} from 'lucide-react'

import '../../styles/guide.css'

const GUIDE_PATHS = [
  {
    icon: Search,
    step: '01',
    title: 'Explore Environmental Records',

    description:
      'Browse scientific publications, watershed assessments, biodiversity studies, and climate resilience documentation across Nepal’s Churia region.',

    link: '/knowledge',

    cta: 'Browse Repository',
  },

  {
    icon: Upload,
    step: '02',
    title: 'Submit Publications',

    description:
      'Universities, institutions, and researchers can contribute reports, datasets, and peer-reviewed environmental documentation.',

    link: '/auth/register',

    cta: 'Become Contributor',
  },

  {
    icon: ClipboardCheck,
    step: '03',
    title: 'Editorial Validation',

    description:
      'Every publication undergoes structured institutional review to maintain scientific credibility and government archival standards.',

    link: '/about',

    cta: 'Review Framework',
  },

  {
    icon: BookOpen,
    step: '04',
    title: 'Access Knowledge Systems',

    description:
      'Integrated search, semantic indexing, and open-access archival systems support environmental research and public knowledge discovery.',

    link: '/knowledge',

    cta: 'Access Platform',
  },
]

const FEATURES = [
  {
    icon: ShieldCheck,
    title: 'Institutional Integrity',

    text:
      'Government-grade publication standards and scientific archival workflows.',
  },

  {
    icon: Database,
    title: 'Integrated Repository',

    text:
      'Centralized environmental records connecting research institutions and ministries.',
  },

  {
    icon: Globe2,
    title: 'Open Knowledge Access',

    text:
      'Publicly accessible climate and watershed intelligence systems for Nepal.',
  },
]

export default function SiteGuideSection() {
  return (
    <section className="guide-section">
      {/* GRID */}

      <div className="guide-grid-bg" />

      {/* CONTENT */}

      <div className="guide-container">
        {/* HEADER */}

        <motion.div
          initial={{
            opacity: 0,
            y: 30,
          }}
          whileInView={{
            opacity: 1,
            y: 0,
          }}
          viewport={{ once: true }}
          transition={{
            duration: 0.8,
          }}
          className="guide-header"
        >
          <div className="guide-section-tag">
            SECTION 03
          </div>

          <div className="guide-header-layout">
            <h2 className="guide-heading">
              Access the BRCRN
              Knowledge Infrastructure
            </h2>

            <div className="guide-intro-panel">
              Environmental research,
              publication workflows,
              archival systems, and
              collaborative institutional
              access developed for Nepal’s
              Churia climate resilience
              programme.
            </div>
          </div>
        </motion.div>

        {/* GUIDE LIST */}

        <div className="guide-list">
          {GUIDE_PATHS.map(
            (item, index) => {
              const Icon = item.icon

              return (
                <motion.article
                  key={item.step}
                  initial={{
                    opacity: 0,
                    y: 40,
                  }}
                  whileInView={{
                    opacity: 1,
                    y: 0,
                  }}
                  viewport={{
                    once: true,
                  }}
                  transition={{
                    duration: 0.7,
                    delay:
                      index * 0.08,
                  }}
                  className="guide-record"
                >
                  {/* LEFT */}

                  <aside className="guide-sidebar">
                    <div className="guide-step">
                      {item.step}
                    </div>

                    <div className="guide-icon">
                      <Icon size={20} />
                    </div>
                  </aside>

                  {/* CENTER */}

                  <div className="guide-main">
                    <div className="guide-label">
                      PLATFORM WORKFLOW
                    </div>

                    <h3 className="guide-title">
                      {item.title}
                    </h3>

                    <p className="guide-description">
                      {
                        item.description
                      }
                    </p>
                  </div>

                  {/* RIGHT */}

                  <div className="guide-action">
                    <Link
                      href={item.link}
                      className="guide-link"
                    >
                      <span>
                        {item.cta}
                      </span>

                      <ArrowUpRight
                        size={16}
                      />
                    </Link>
                  </div>
                </motion.article>
              )
            }
          )}
        </div>

        {/* FEATURE STRIP */}

        <motion.div
          initial={{
            opacity: 0,
            y: 20,
          }}
          whileInView={{
            opacity: 1,
            y: 0,
          }}
          viewport={{ once: true }}
          transition={{
            duration: 0.8,
          }}
          className="guide-features"
        >
          {FEATURES.map(
            (feature) => {
              const Icon =
                feature.icon

              return (
                <div
                  key={feature.title}
                  className="guide-feature"
                >
                  <div className="guide-feature-icon">
                    <Icon size={20} />
                  </div>

                  <div>
                    <h4>
                      {feature.title}
                    </h4>

                    <p>
                      {feature.text}
                    </p>
                  </div>
                </div>
              )
            }
          )}
        </motion.div>
      </div>
    </section>
  )
}