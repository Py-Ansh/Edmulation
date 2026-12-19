import Link from "next/link";
import Crystal from "@/components/Crystal";
import ExploreSection from "@/components/ExploreSection";

export default function Home() {
  return (
    <main className="landing">
      <div className="relative">
        <div className="wire-grid" />
        <div className="grid-fade" />

        <div className="ambient-glow" />

        <div className="crystal-container !top-[85%]">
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
      </div>

      <section
        className="relative z-50 w-full border-t border-white/[0.08] bg-[#07070a] px-6 py-24 sm:py-32"
        id="discover"
      >
        <div className="mx-auto max-w-6xl">

          <div className="mx-auto max-w-3xl text-center">


            <h2 className="mt-6 text-3xl font-bold leading-tight tracking-tight text-zinc-100 sm:text-4xl md:text-5xl">
              Learn by seeing
              <br />
              <span className="text-violet-400">Understand by doing</span>
            </h2>

            <p className="mx-auto mt-7 max-w-2xl text-sm leading-8 text-zinc-400 sm:text-base">
              Some concepts are difficult to understand from a textbook
              alone. A diagram can explain the idea, but watching it happen
              makes it easier to connect the theory with reality.
              EDMULATION brings physics and mathematics to life through
              interactive simulations, visual explanations, and hands-on
              experimentation.
            </p>

            <div className="mt-9 flex justify-center">
              <Link
                href="/simulations"
                className="rounded-md bg-violet-600 px-7 py-3.5 text-xs font-semibold tracking-wider text-white transition-all duration-300 hover:bg-violet-500 hover:shadow-lg hover:shadow-violet-500/20"
              >
                EXPLORE SIMULATIONS
              </Link>
            </div>
          </div>

          <div className="mt-24 grid grid-cols-1 gap-10 border-y border-white/[0.08] py-12 md:grid-cols-3 md:gap-12">

            <div>
              <span className="text-sm font-medium text-violet-400">01</span>
              <h3 className="mt-4 text-lg font-semibold text-zinc-100">
                See concepts in action
              </h3>
              <p className="mt-3 text-sm leading-7 text-zinc-400">
                Explore how objects move, forces interact, and physical
                systems behave. Use visual models to understand what
                equations describe.
              </p>
            </div>

            <div>
              <span className="text-sm font-medium text-violet-400">02</span>
              <h3 className="mt-4 text-lg font-semibold text-zinc-100">
                Experiment with variables
              </h3>
              <p className="mt-3 text-sm leading-7 text-zinc-400">
                Change values such as velocity, mass, gravity, and angle.
                Observe the results and understand how each variable
                affects the outcome.
              </p>
            </div>

            <div>
              <span className="text-sm font-medium text-violet-400">03</span>
              <h3 className="mt-4 text-lg font-semibold text-zinc-100">
                Approach problems differently
              </h3>
              <p className="mt-3 text-sm leading-7 text-zinc-400">
                Work through problems using mathematical reasoning,
                graphs, observations, and visual explanations instead
                of relying on a single method.
              </p>
            </div>

          </div>

          <div className="mx-auto mt-20 max-w-3xl text-center">
            <h3 className="text-2xl font-semibold tracking-tight text-zinc-100 sm:text-3xl">
              Built around curiosity, not memorization
            </h3>

            <p className="mt-5 text-sm leading-8 text-zinc-400 sm:text-base">
              Whether you are studying a new topic, preparing for an exam,
              or simply curious about how something works, EDMULATION gives
              you a space to explore ideas at your own pace. Learn the
              fundamentals, test your understanding, and make connections
              between mathematics, physics, and the world around you.
            </p>
          </div>

        </div>
      </section>

    </main>
  );
}
