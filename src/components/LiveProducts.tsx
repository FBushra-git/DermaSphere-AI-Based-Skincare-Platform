"use client";

import { useEffect, useState } from "react";
import { apiRequest, notifyCartUpdated } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { products as featuredProducts } from "@/data/storefront";
import { ProductImage } from "@/components/ProductImage";

type Product = {
  id: string;
  name: string;
  brand: string;
  description: string;
  price: number | string;
  image_url: string | null;
  average_rating: number;
  review_count: number;
  available_quantity: number;
};

const formatPrice = formatMoney;

export function LiveProducts({
  limit = 20,
  query = "",
}: {
  limit?: number;
  query?: string;
}) {
  const [items, setItems] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const params = new URLSearchParams({
      page_size: String(limit),
      in_stock: "true",
    });
    if (query) params.set("q", query);
    apiRequest<{ items: Product[] }>("/api/products?" + params.toString())
      .then((response) => setItems(response.items))
      .catch((error: unknown) => {
        setNotice(
          error instanceof Error
            ? error.message
            : "Could not load live products.",
        );
      })
      .finally(() => setLoading(false));
  }, [limit, query]);

  async function add(item: Product, action: "cart" | "wishlist") {
    try {
      if (action === "cart") {
        await apiRequest("/api/cart/items", {
          method: "POST",
          body: JSON.stringify({ product_id: item.id, quantity: 1 }),
        });
        notifyCartUpdated();
      } else {
        await apiRequest("/api/wishlist/" + item.id, { method: "POST" });
      }
      setNotice(action === "cart" ? "Added to your bag." : "Saved to your wishlist.");
    } catch (error) {
      setNotice(
        error instanceof Error
          ? error.message
          : "Could not save this product.",
      );
    }
  }

  return (
    <>
      {notice && (
        <p className="dashboard-notice" role="status">
          {notice}
        </p>
      )}
      {loading ? (
        <p className="empty-state">Finding products for your routine…</p>
      ) : items.length ? (
        <div className="product-grid">
          {items.map((item) => (
            <article className="product-card" key={item.id}>
              <a
                className="product-image live-product-image"
                href={"/products/" + item.id}
              >
                <ProductImage
                  src={item.image_url}
                  brand={item.brand}
                  productName={item.name}
                />
                <span className="stock-label">
                  {item.available_quantity} in stock
                </span>
              </a>
              <div className="product-details">
                <span className="product-brand">{item.brand}</span>
                <h3>
                  <a href={"/products/" + item.id}>{item.name}</a>
                </h3>
                <div
                  className="rating"
                  aria-label={item.average_rating + " out of 5 stars"}
                >
                  ★★★★★{" "}
                  <span>
                    {item.average_rating
                      ? item.average_rating.toFixed(1)
                      : "New"}{" "}
                    <small>({item.review_count})</small>
                  </span>
                </div>
                <div className="product-buy">
                  <b>{formatPrice(item.price)}</b>
                  <span className="stock">● Available</span>
                </div>
                <div className="live-product-actions">
                  <button
                    className="button primary add-button"
                    onClick={() => add(item, "cart")}
                  >
                    Add to bag
                  </button>
                  <button
                    className="live-wishlist"
                    onClick={() => add(item, "wishlist")}
                    aria-label={"Save " + item.name + " to wishlist"}
                  >
                    ♡
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <>
          <div className="demo-catalog-note" role="status">
            <span>DEMO CATALOG</span>
            Sample listings are for layout preview only. Product photos are
            unavailable until verified catalog images are added.
          </div>
          <div className="product-grid">
            {featuredProducts.slice(0, limit).map((item) => (
              <article className="product-card featured-preview" key={item.name}>
                <a
                  className="product-image"
                  href="/products"
                  aria-label={"Explore " + item.name}
                  style={{ backgroundColor: item.tint }}
                >
                  <ProductImage
                    src={null}
                    brand={item.brand}
                    productName={item.name}
                    alt={`${item.brand} ${item.name} demo listing`}
                  />
                  <span className="product-tag">Demo</span>
                </a>
                <div className="product-details">
                  <span className="product-brand">{item.brand}</span>
                  <h3>
                    <a href="/products">{item.name}</a>
                  </h3>
                  <div
                    className="rating"
                    aria-label={item.rating + " out of 5 stars"}
                  >
                    ★★★★★ <span>{item.rating}</span>
                  </div>
                  <div className="product-buy">
                    <b>{item.price}</b>
                  </div>
                  <a
                    className="button primary add-button"
                    href={"/products?q=" + encodeURIComponent(item.brand)}
                  >
                    Explore brand
                  </a>
                </div>
              </article>
            ))}
          </div>
        </>
      )}
    </>
  );
}
