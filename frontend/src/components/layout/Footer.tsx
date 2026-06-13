'use client'

import Link from 'next/link'

import {
  ArrowUpRight,
  Mail,
  MapPin,
  Phone,
  ShieldCheck,
} from 'lucide-react'

import '../../styles/footer.css'

const FOOTER_LINKS = {
  Repository: [
    {
      label: 'Browse Publications',
      href: '/knowledge',
    },

    {
      label: 'Research Papers',
      href: '/knowledge?type=research_paper',
    },

    {
      label: 'Journal Articles',
      href: '/knowledge?type=journal',
    },

    {
      label: 'Brochures',
      href: '/knowledge?type=brochure',
    },
  ],

  Contributions: [
    {
      label: 'Submit Research',
      href: '/publisher/submit',
    },

    {
      label: 'Editorial Workflow',
      href: '/about#review',
    },

    {
      label: 'Institutional Access',
      href: '/auth/register',
    },

    {
      label: 'Publication Standards',
      href: '/about#guidelines',
    },
  ],

  About: [
    {
      label: 'About BRCRN',
      href: '/about',
    },

    {
      label: 'Churia Region',
      href: '/about#churia',
    },

    {
      label: 'Government Partners',
      href: '/about#partners',
    },

    {
      label: 'Contact Office',
      href: '/contact',
    },
  ],
}

export function Footer() {
  return (
    <footer className="footer">
      {/* GRID */}

      <div className="footer-grid-bg" />

      {/* CONTENT */}

      <div className="footer-container">
        {/* TOP */}

        <div className="footer-top">
          {/* LEFT */}

          <div className="footer-brand">
            <div className="footer-gov-label">
              Government of Nepal
            </div>

            <h2 className="footer-title">
              BRCRN Knowledge Center
            </h2>

            <div className="footer-subtitle">
              Ministry of Forests and
              Environment
            </div>

            <p className="footer-description">
              National environmental
              knowledge repository for
              research, watershed
              intelligence, biodiversity
              documentation, and climate
              resilience systems across
              Nepal’s Churia landscape.
            </p>

            {/* CONTACT */}

            <div className="footer-contact-list">
              <div className="footer-contact-item">
                <MapPin size={16} />

                <span>
                  Babarmahal,
                  Kathmandu, Nepal
                </span>
              </div>

              <div className="footer-contact-item">
                <Mail size={16} />

                <span>
                  knowledge@brcrn.gov.np
                </span>
              </div>

              
            </div>

            {/* BADGES */}

            <div className="footer-badges">
              {[
                'Government of Nepal',
                'MoFE',
                'GCF FP118',
                'BRCRN',
              ].map((item) => (
                <div
                  key={item}
                  className="footer-badge"
                >
                  {item}
                </div>
              ))}
            </div>
          </div>

          {/* RIGHT */}

          <div className="footer-links-grid">
            {Object.entries(
              FOOTER_LINKS
            ).map(([title, links]) => (
              <div
                key={title}
                className="footer-column"
              >
                <h3>
                  {title}
                </h3>

                <ul>
                  {links.map((link) => (
                    <li key={link.href}>
                      <Link
                        href={link.href}
                      >
                        {link.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        {/* MIDDLE */}

        <div className="footer-middle">
          <div className="footer-security">
            <ShieldCheck size={16} />

            Government archival standards
            and institutional publication
            workflows.
          </div>

          <Link
            href="/knowledge"
            className="footer-repository-link"
          >
            Access National Repository

            <ArrowUpRight size={16} />
          </Link>
        </div>

        {/* BOTTOM */}

        <div className="footer-bottom">
          <div className="footer-copyright">
            © 2025 Government of Nepal ·
            Ministry of Forests and
            Environment · BRCRN Programme
          </div>

          <div className="footer-bottom-links">
            <Link href="/privacy">
              Privacy Policy
            </Link>

            <Link href="/terms">
              Terms of Use
            </Link>

            <a
              href="https://mofe.gov.np"
              target="_blank"
              rel="noopener noreferrer"
            >
              mofe.gov.np
            </a>
          </div>
        </div>
      </div>
    </footer>
  )
}