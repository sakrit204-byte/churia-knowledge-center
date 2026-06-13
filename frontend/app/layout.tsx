import type { Metadata, Viewport } from 'next'

import {
  Oxanium,
  DM_Sans,
  JetBrains_Mono,
  Noto_Sans_Devanagari,
} from 'next/font/google'

import 'maplibre-gl/dist/maplibre-gl.css'
import '../src/styles/globals.css'

import { Navbar } from '../src/components/layout/Navbar'
import { Footer } from '../src/components/layout/Footer'

import { AuthProvider } from '../src/context/AuthContext'

const oxanium = Oxanium({
  subsets: ['latin'],
  weight: ['300', '400', '500', '600', '700', '800'],
  variable: '--font-oxanium',
  display: 'swap',
})

const dmSans = DM_Sans({
  subsets: ['latin'],
  weight: ['300', '400', '500', '600'],
  variable: '--font-dm-sans',
  display: 'swap',
})

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  weight: ['300', '400', '500'],
  variable: '--font-jetbrains-mono',
  display: 'swap',
})

const notoDevanagari = Noto_Sans_Devanagari({
  subsets: ['devanagari'],
  weight: ['300', '400', '600'],
  variable: '--font-noto-devanagari',
  display: 'swap',
})

export const metadata: Metadata = {
  title: {
    default: 'BRCRN Knowledge Center',
    template: '%s | BRCRN',
  },
  description: 'BRCRN Interactive Knowledge Center',
}

export const viewport: Viewport = {
  themeColor: '#050810',
  width: 'device-width',
  initialScale: 1,
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html
      lang="en"
      className={`${oxanium.variable} ${dmSans.variable} ${jetbrainsMono.variable} ${notoDevanagari.variable}`}
      suppressHydrationWarning
    >
      <body className="bg-black text-white antialiased">

        <AuthProvider>

          <Navbar />

          <main className="min-h-screen">
            {children}
          </main>

          <Footer />

        </AuthProvider>

      </body>
    </html>
  )
}