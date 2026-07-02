'use client'

import HeroGis from '../../src/components/home/HeroGis'
import { ChuriaIntroSection } from '../../src/components/home/ChuriaIntroSection'
import { ExploreDatasetsSection } from '../../src/components/home/Exploredatasetssection'
import SiteGuideSection from '../../src/components/home/SiteGuideSection'

export default function Page() {

  return (
    <main>

      <HeroGis />

      <ChuriaIntroSection />

      <ExploreDatasetsSection />

      <SiteGuideSection />

    </main>
  )
}