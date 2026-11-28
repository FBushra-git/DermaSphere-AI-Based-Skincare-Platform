"use client";

import { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { LiveProducts } from "@/components/LiveProducts";
import {
  articles as featuredArticles,
  concerns as featuredConcerns,
} from "@/data/storefront";

type Label = { id: string; name: string; description: string | null };
type Article = {
  id: string;
  title: string;
  description: string | null;
  category: string;
  url: string | null;
  icon?: string;
  image?: string;
};

const tones = ["rose", "lilac", "sand", "sage", "peach", "pink"];
const sampleConcernsNote =
  "Showing sample skin concerns while the live concern catalog is unavailable.";
const sampleArticlesNote =
  "Showing sample learning guides because no published journal articles are available yet.";

function Heading({
  kicker,
  title,
  subtitle,
  link,
  href = "/products",
}: {
  kicker: string;
  title: string;
  subtitle: string;
  link: string;
  href?: string;
}) {
  return (
    <div className="section-heading">
      <div>
        <span className="eyebrow">{kicker}</span>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
      <a className="text-link" href={href}>
        {link} →
      </a>
    </div>
  );
}

export function StorefrontSections() {
  const [categories, setCategories] = useState<Label[]>([]);
  const [categoryCounts, setCategoryCounts] = useState<Record<string, number>>({});
  const [concerns, setConcerns] = useState<Label[]>([]);
  const [articles, setArticles] = useState<Article[]>([]);
  const [contentNotice, setContentNotice] = useState("");

  useEffect(() => {
    apiRequest<Label[]>("/api/categories")
      .then(async (items) => {
        setCategories(items);
        const counts = await Promise.all(
          items.map(async (item) => {
            const result = await apiRequest<{ total: number }>(
              `/api/products?category_id=${encodeURIComponent(item.id)}&page_size=1`,
            );
            return [item.id, result.total] as const;
          }),
        );
        setCategoryCounts(Object.fromEntries(counts));
      })
      .catch((error: unknown) => {
        console.error("Could not load product categories.", error);
        setContentNotice("Product categories could not be loaded from the catalog.");
      });

    apiRequest<Label[]>("/api/skin-concerns")
      .then((items) => {
        setConcerns(items);
        if (!items.length) setContentNotice(sampleConcernsNote);
      })
      .catch((error: unknown) => {
        console.error("Could not load skin concerns.", error);
        setContentNotice(sampleConcernsNote);
      });

    apiRequest<Article[]>("/api/content")
      .then((items) => {
        setArticles(items);
        if (!items.length) setContentNotice(sampleArticlesNote);
      })
      .catch((error: unknown) => {
        console.error("Could not load learning guides.", error);
        setContentNotice(sampleArticlesNote);
      });
  }, []);

  const benefits = [
    ["✓", "Thoughtfully selected", "Products worth knowing"],
    ["◌", "Ingredient clarity", "Know what goes on your skin"],
    ["✳", "Made personal", "Guidance for your skin"],
    ["♡", "Care you can trust", "Your wellbeing comes first"],
  ];
  const concernCards: {
    id?: string;
    name: string;
    count: string;
    tone: string;
    image: string;
  }[] = concerns.length
    ? concerns.map((item, index) => ({
        id: item.id,
        name: item.name,
        count: "Explore products",
        tone: tones[index % tones.length],
        image: featuredConcerns[index % featuredConcerns.length].image,
      }))
    : featuredConcerns;
  const articleCards: Article[] = articles.length
    ? articles.slice(0, 4)
    : featuredArticles.map((article) => ({
        id: article.id,
        title: article.title,
        description: article.copy,
        category: article.kind,
        url: null,
        icon: article.icon,
        image: article.image,
      }));

  return (
    <>
      {contentNotice && (
        <p className="storefront-notice" role="status">
          {contentNotice}
        </p>
      )}
      <section className="trust-bar" aria-label="Why shop DermaSphere">
        {benefits.map(([icon, title, text]) => (
          <div className="trust-item" key={title}>
            <span className="trust-icon">{icon}</span>
            <span>
              <b>{title}</b>
              <small>{text}</small>
            </span>
          </div>
        ))}
      </section>

      <section className="section" id="concerns">
        <Heading
          kicker="FIND YOUR KIND OF CARE"
          title="Shop by skin concern"
          subtitle="A thoughtful place to start, whatever your skin needs."
          link="Explore all concerns"
          href="/products"
        />
        <div className="concern-grid">
          {concernCards.map((item) => (
            <a
              className="concern-card"
              href={
                item.id
                  ? `/products?skin_concern_id=${encodeURIComponent(item.id)}`
                  : "/products"
              }
              key={item.id || item.name}
            >
              <span className={`concern-art tone-${item.tone}`}>
                <img src={item.image} alt="" loading="lazy" />
                <span className="concern-overlay" />
              </span>
              <b>{item.name}</b>
              <small>{item.count}</small>
            </a>
          ))}
        </div>
      </section>

      <section className="section category-section" id="categories">
        <Heading
          kicker="SHOP THE ESSENTIALS"
          title="Start with a category"
          subtitle="Browse the approved products currently available from our sellers."
          link="View all products"
        />
        <div className="concern-grid">
          {categories.map((category, index) => (
            <a
              className="concern-card category-card"
              href={`/products?category_id=${encodeURIComponent(category.id)}`}
              key={category.id}
            >
              <span
                className={`concern-art tone-${tones[index % tones.length]}`}
                style={{ display: "grid", placeItems: "center" }}
              >
                <span
                  className="category-mark"
                  aria-hidden="true"
                  style={{
                    position: "relative",
                    zIndex: 1,
                    color: "#ffffff",
                    font: "500 48px 'Playfair Display', serif",
                  }}
                >
                  {category.name.slice(0, 1)}
                </span>
              </span>
              <b>{category.name}</b>
              <small>{categoryCounts[category.id] ?? 0} approved products</small>
            </a>
          ))}
        </div>
      </section>

      <section className="section product-section" id="shop">
        <Heading
          kicker="A FEW GOOD THINGS"
          title="Meet your new favourites"
          subtitle="Approved, in-stock picks from our sellers."
          link="Shop all products"
        />
        <LiveProducts limit={5} />
      </section>

      <section className="assistant-banner" id="assistant">
        <div className="assistant-copy">
          <span className="eyebrow">A LITTLE HELP, WHEN YOU NEED IT</span>
          <h2>Not sure where to begin?</h2>
          <p>
            Tell us about your skin, your routine, and what matters to you.
            We’ll help you find a thoughtful next step.
          </p>
          <a className="button primary" href="/assistant">
            Start a skin conversation →
          </a>
          <small>
            General skincare guidance with product matching from our catalog.
          </small>
        </div>
        <div className="chat-preview">
          <div className="chat-top">
            <span className="chat-avatar">✳</span>
            <span>
              <b>DermaSphere assistant</b>
              <small>Here to help you explore</small>
            </span>
            <span className="online-dot" />
          </div>
          <div className="chat-message">
            Share a skin type, concern, or ingredient you’d like to understand.
            <span>Explore</span>
          </div>
          <div className="suggestions">
            <a href="/assistant">Find suitable products</a>
            <a href="/assistant">Explain an ingredient</a>
          </div>
          <div className="chat-input">
            Your information stays in your account <span>✳</span>
          </div>
        </div>
        <span className="banner-decoration">✿</span>
      </section>

      <section className="section education-section" id="learn">
        <Heading
          kicker="A LITTLE MORE KNOWLEDGE"
          title="Get to know your skin"
          subtitle="Clear, kind, and useful skincare education."
          link="Visit the journal"
          href="/learn"
        />
        <div className="education-grid">
          {articleCards.map((article, index) => (
            <a
              className="article-card"
              href={
                article.url ||
                `/learn?article=${encodeURIComponent(article.id)}`
              }
              key={article.id}
            >
              <div className={`article-art article-art-${index}`}>
                <img
                  src={article.image || featuredArticles[index].image}
                  alt=""
                  loading="lazy"
                />
                <small>{article.category}</small>
              </div>
              <div className="article-info">
                <span className="eyebrow">{article.category}</span>
                <h3>{article.title}</h3>
                <p>{article.description || "A useful guide from DermaSphere."}</p>
                <span className="read-link">Read more →</span>
              </div>
            </a>
          ))}
        </div>
      </section>
    </>
  );
}
