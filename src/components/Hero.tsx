import Image from "next/image";

export function Hero() {
  return (
    <section className="hero" id="home" aria-labelledby="hero-title">
      <div className="hero-art">
        <Image
          src="/banner.png"
          alt="DermaSphere skincare products and botanical details"
          fill
          priority
          sizes="(max-width: 800px) 100vw, 92vw"
        />
      </div>
      <div className="hero-copy">
        <span className="eyebrow">A LITTLE MORE YOU, EVERY DAY</span>
        <h1 id="hero-title">
          Your skin,
          <br />
          <em>your routine.</em>
        </h1>
        <p>
          Discover trusted skincare, understand your ingredients, and build a
          routine that fits your skin and budget.
        </p>
        <div className="hero-actions">
          <a className="button primary" href="#shop">
            Explore products <span>→</span>
          </a>
          <a className="button outline" href="#assistant">
            ✳ &nbsp;Ask DermaSphere AI
          </a>
        </div>
        <div className="hero-note">
          <span>✓</span> Thoughtful skincare starts with understanding your
          skin.
        </div>
      </div>
    </section>
  );
}
