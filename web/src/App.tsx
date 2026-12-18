import { Nav } from './components/Nav'
import { Hero } from './components/Hero'
import { Headlines } from './components/Headlines'
import { Stats } from './components/Stats'
import { Triage } from './components/Triage'
import { InteractiveClassify } from './components/InteractiveClassify'
import { QuorumChat } from './components/QuorumChat'
import { Moat } from './components/Moat'
import { ClosedLoop } from './components/ClosedLoop'
import { Runs } from './components/Runs'
import { Gate } from './components/Gate'
import { Memory } from './components/Memory'
import { Findings } from './components/Findings'
import { Blocks } from './components/Blocks'
import { Footer } from './components/Footer'

export default function App() {
  return (
    <div className="min-h-screen bg-night-950">
      <Nav />
      <main>
        <Hero />
        <Headlines />
        <Stats />
        <Triage />
        <InteractiveClassify />
        <QuorumChat />
        <Moat />
        <ClosedLoop />
        <Runs />
        <Gate />
        <Memory />
        <Findings />
        <Blocks />
      </main>
      <Footer />
    </div>
  )
}
