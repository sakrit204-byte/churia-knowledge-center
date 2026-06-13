'use client'

import { useEffect } from 'react'
import axios from 'axios'

import HeroSection from '../../src/components/home/HeroSection'
import { ChuriaIntroSection } from '../../src/components/home/ChuriaIntroSection'
import { ExploreDatasetsSection } from '../../src/components/home/Exploredatasetssection'
import SiteGuideSection from '../../src/components/home/SiteGuideSection'

export default function Page() {

  useEffect(() => {

    axios
      .get('http://127.0.0.1:8000/openapi.json')
      .then((res) => {
        console.log('✅ Backend Connected:', res.data)
      })
      .catch((err) => {
        console.error('❌ Backend Connection Failed:', err)
      })

  }, [])

  return (
    <main className="page-offset">

      <HeroSection />

      <ChuriaIntroSection />

      <ExploreDatasetsSection />

      <SiteGuideSection />

    </main>
  )
}