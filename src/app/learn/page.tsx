"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Header } from "@/components/Header";
import { apiRequest } from "@/lib/api";
import { articles as demoArticles } from "@/data/storefront";

type Article = {
  id: string;
  title: string;
  description: string | null;
  category: string;
  source: string | null;
  url: string | null;
  image?: string;
  content?: string[];
};

const categories = [
  "All",
  "Ingredient guide",
  "Skincare basics",
  "Routine guide",
  "Skincare tips",
  "Product usage",
  "Video",
];
const articleImages = demoArticles.map((article) => article.image);

export default function LearnPage() {
  const [articles, setArticles] = useState<Article[]>([]);
  const [category, setCategory] = useState("All");
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [selectedId, setSelectedId] = useState("");

  useEffect(() => {
    apiRequest<Article[]>("/api/content")
      .then((items) => {
        setArticles(
          items.length
            ? items
            : demoArticles.map((article) => ({
                id: article.id,
                title: article.title,
                description: article.copy,
                category: article.kind,
                source: "DERMASPHERE DEMO GUIDE",
                url: null,
                image: article.image,
                content: article.content,
              })),
        );
      })
      .catch((reason: unknown) => {
        console.error("Could not load learning resources.", reason);
        setError(
          "Showing sample skincare guides while the learning library is unavailable.",
        );
        setArticles(
          demoArticles.map((article) => ({
            id: article.id,
            title: article.title,
            description: article.copy,
            category: article.kind,
            source: "DERMASPHERE DEMO GUIDE",
            url: null,
            image: article.image,
            content: article.content,
          })),
        );
      });
  }, []);

  useEffect(() => {
    const articleId = new URLSearchParams(window.location.search).get("article");
    setSelectedId(articleId || "");
  }, [articles]);

  const selectedArticle = articles.find((article) => article.id === selectedId);
  const visible = useMemo(
    () =>
      articles.filter((article) => {
        const categoryMatches =
          category === "All" ||
          article.category.toLowerCase() === category.toLowerCase();
        const term = query.trim().toLowerCase();
        return (
          categoryMatches &&
          (!term ||
            `${article.title} ${article.description ?? ""} ${article.category}`
              .toLowerCase()
              .includes(term))
        );
      }),
    [articles, category, query],
  );

  return (
    <>
      <Header />
      <main className="learning-page">
        <div className="learning-hero">
          <span className="eyebrow">A LITTLE MORE KNOWLEDGE</span>
          <h1>Skincare, made clearer.</h1>
          <p>
            Gentle, practical guides to help you make sense of ingredients,
            routines, and product use.
          </p>
          <label className="learning-search">
            <span className="sr-only">Search learning resources</span>
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search skincare guides…"
            />
          </label>
        </div>

        <div className="learn-toolbar">
          <div className="learn-categories" aria-label="Filter by category">
            {categories.map((item) => (
              <button
                className={
                  category === item ? "filter-chip active" : "filter-chip"
                }
                key={item}
                type="button"
                onClick={() => setCategory(item)}
              >
                {item}
              </button>
            ))}
          </div>
          <Link className="text-link" href="/ingredients">
            Explore ingredient directory →
          </Link>
        </div>

        {error && (
          <p className="learning-demo-note" role="status">
            {error}
          </p>
        )}

        {selectedArticle ? (
          <article className="learning-article">
            <Link
              className="text-link"
              href="/learn"
              onClick={() => setSelectedId("")}
            >
              ← Back to all guides
            </Link>
            <div className="learning-article-image">
              <img
                src={selectedArticle.image || articleImages[0]}
                alt=""
              />
              <span>{selectedArticle.category}</span>
            </div>
            <span className="eyebrow">
              {selectedArticle.source || "DERMASPHERE GUIDE"}
            </span>
            <h2>{selectedArticle.title}</h2>
            {selectedArticle.content?.length ? (
              selectedArticle.content.map((paragraph) => (
                <p key={paragraph}>{paragraph}</p>
              ))
            ) : (
              <p>
                {selectedArticle.description ||
                  "An educational resource for thoughtful skincare."}
              </p>
            )}
            {selectedArticle.url && (
              <a
                className="button outline"
                href={selectedArticle.url}
                target="_blank"
                rel="noreferrer"
              >
                Open source resource ↗
              </a>
            )}
            <p className="learning-disclaimer">
              This guide is for general education and is not a substitute for
              medical advice.
            </p>
          </article>
        ) : (
          <>
            <section className="learn-grid" aria-label="Educational resources">
              {visible.map((article, index) => (
                <article className="learn-card" key={article.id}>
                  <div className={`learn-art learn-art-${index % 5}`}>
                    <img
                      src={
                        article.image ||
                        articleImages[index % articleImages.length]
                      }
                      alt=""
                      loading="lazy"
                    />
                    <small>{article.category}</small>
                  </div>
                  <div className="learn-card-body">
                    <span className="eyebrow">
                      {article.source || "DERMASPHERE GUIDE"}
                    </span>
                    <h2>{article.title}</h2>
                    <p>
                      {article.description ||
                        "An educational resource for thoughtful skincare."}
                    </p>
                    <Link
                      className="text-link"
                      href={`/learn?article=${encodeURIComponent(article.id)}`}
                      onClick={() => setSelectedId(article.id)}
                    >
                      Read guide →
                    </Link>
                  </div>
                </article>
              ))}
            </section>
            {visible.length === 0 && (
              <div className="shop-empty">
                <h2>No guides match this view</h2>
                <p>
                  Try another search or category. New resources will appear
                  here when published.
                </p>
                <button
                  className="button outline"
                  type="button"
                  onClick={() => {
                    setCategory("All");
                    setQuery("");
                  }}
                >
                  Show all resources
                </button>
              </div>
            )}
          </>
        )}
      </main>
    </>
  );
}
