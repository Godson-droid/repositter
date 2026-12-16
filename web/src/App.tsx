import { Nav } from './components/Nav'
import { Hero } from './components/Hero'
import { Headlines } from './components/Headlines'
import { Stats } from './components/Stats'
import { Triage } from './components/Triage'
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
        <Hero /><section style={{padding:"16px",textAlign:"center"}}><a href="https://github.com/Godson-droid/repositter/blob/main/JUDGE.md">JUDGE path: 65 tests, offline 11 checks, setup with your own key</a></section>
        <Headlines />
        <Stats />
        <Triage />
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
