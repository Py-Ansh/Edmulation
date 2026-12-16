import Link from "next/link";
import Crystal from "@/components/Crystal";

export default function Home() {
  return (
    <main className="landing">

      <div className="wire-grid" />
      <div className="grid-fade" />

      <div className="ambient-glow" />

      <div className="crystal-container">
        <Crystal />
      </div>

      <header className="hero-header">
        <Link href="/" className="logo">
          EDMULATION
        </Link>

        <span className="header-caption">
          INTERACTIVE LEARNING PLATFORM
        </span>
      </header>

      <section className="hero">

        <h1 className="main-title">
          EDMULATION
        </h1>

        <h2 className="main-tagline">
          SEE THE <span>UNSEEN</span>
        </h2>

        <p className="hero-description">
          Discover the science behind the world around you.
          Explore interactive simulations, experiment with
          physics and mathematics, and turn complex concepts
          into experiences you can see, control, and understand.
        </p>

        <div className="hero-actions">
          <Link href="/simulations" className="primary-button rounded-md hover:scale-[1.02] transition-all">
            EXPLORE SIMULATIONS
          </Link>
        </div>

      </section>

      <section className="discover-section" id="discover">
        
      </section>

    </main>
  );
}
