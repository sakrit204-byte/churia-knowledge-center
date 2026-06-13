import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        // ── Core Palette ──────────────────────────────────────
        void:    '#050810',        // page background — deepest space
        cosmos:  '#0A0F1E',        // card backgrounds
        nebula:  '#111827',        // elevated surfaces
        horizon: '#1A2235',        // borders, separators

        // ── Accent ────────────────────────────────────────────
        cyan:    {
          DEFAULT: '#22D3EE',
          dim:     '#0891B2',
          glow:    '#67E8F9',
        },
        emerald: {
          DEFAULT: '#10B981',
          dim:     '#059669',
          glow:    '#6EE7B7',
        },
        amber:   {
          DEFAULT: '#F59E0B',
          dim:     '#D97706',
          glow:    '#FCD34D',
        },
        crimson: {
          DEFAULT: '#EF4444',
          dim:     '#DC2626',
          glow:    '#FCA5A5',
        },
        gold:    {
          DEFAULT: '#C8973A',
          glow:    '#F5C842',
        },

        // ── Text ──────────────────────────────────────────────
        'text-primary':   '#F1F5F9',
        'text-secondary': '#94A3B8',
        'text-muted':     '#475569',
        'text-accent':    '#22D3EE',
      },

      fontFamily: {
        // Display — techy, geometric authority
        display: ['var(--font-oxanium)', 'monospace'],
        // Body — elegant, readable
        sans:    ['var(--font-dm-sans)', 'sans-serif'],
        // Data / code / metadata
        mono:    ['var(--font-jetbrains-mono)', 'monospace'],
        // Nepali script
        nepali:  ['var(--font-noto-devanagari)', 'serif'],
      },

      fontSize: {
        '2xs': ['0.625rem', { lineHeight: '0.875rem' }],
      },

      spacing: {
        '18': '4.5rem',
        '88': '22rem',
        '128': '32rem',
      },

      borderRadius: {
        'sm': '4px',
        DEFAULT: '6px',
        'md': '8px',
        'lg': '12px',
        'xl': '16px',
        '2xl': '24px',
      },

      boxShadow: {
        'glow-cyan':    '0 0 20px rgba(34, 211, 238, 0.15), 0 0 40px rgba(34, 211, 238, 0.05)',
        'glow-emerald': '0 0 20px rgba(16, 185, 129, 0.15), 0 0 40px rgba(16, 185, 129, 0.05)',
        'glow-amber':   '0 0 20px rgba(245, 158, 11, 0.15)',
        'card':         '0 1px 3px rgba(0,0,0,0.4), 0 8px 32px rgba(0,0,0,0.3)',
        'card-hover':   '0 4px 16px rgba(0,0,0,0.5), 0 16px 48px rgba(0,0,0,0.4)',
      },

      backgroundImage: {
        'grid-pattern': `linear-gradient(rgba(34, 211, 238, 0.03) 1px, transparent 1px),
                         linear-gradient(90deg, rgba(34, 211, 238, 0.03) 1px, transparent 1px)`,
        'hero-radial':  'radial-gradient(ellipse 80% 50% at 50% -20%, rgba(34, 211, 238, 0.08) 0%, transparent 60%)',
        'card-shimmer': 'linear-gradient(105deg, transparent 40%, rgba(34,211,238,0.04) 50%, transparent 60%)',
      },

      backgroundSize: {
        'grid': '48px 48px',
      },

      animation: {
        'fade-up':       'fadeUp 0.6s ease forwards',
        'fade-in':       'fadeIn 0.4s ease forwards',
        'slide-right':   'slideRight 0.5s ease forwards',
        'glow-pulse':    'glowPulse 3s ease-in-out infinite',
        'scan-line':     'scanLine 4s linear infinite',
        'float':         'float 6s ease-in-out infinite',
        'counter':       'counter 1.5s ease-out forwards',
        'shimmer':       'shimmer 2s linear infinite',
      },

      keyframes: {
        fadeUp:    { from: { opacity: '0', transform: 'translateY(24px)' }, to: { opacity: '1', transform: 'translateY(0)' } },
        fadeIn:    { from: { opacity: '0' }, to: { opacity: '1' } },
        slideRight:{ from: { opacity: '0', transform: 'translateX(-24px)' }, to: { opacity: '1', transform: 'translateX(0)' } },
        glowPulse: { '0%,100%': { opacity: '0.4' }, '50%': { opacity: '1' } },
        scanLine:  { from: { transform: 'translateY(-100%)' }, to: { transform: 'translateY(100vh)' } },
        float:     { '0%,100%': { transform: 'translateY(0px)' }, '50%': { transform: 'translateY(-12px)' } },
        shimmer:   { from: { backgroundPosition: '-200% 0' }, to: { backgroundPosition: '200% 0' } },
      },

      transitionTimingFunction: {
        'expo': 'cubic-bezier(0.16, 1, 0.3, 1)',
        'back': 'cubic-bezier(0.34, 1.56, 0.64, 1)',
      },
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
  ],
}

export default config
