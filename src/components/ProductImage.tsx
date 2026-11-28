"use client";

import { useState } from "react";

type ProductImageProps = {
  src: string | null;
  brand: string;
  productName: string;
  alt?: string;
  className?: string;
  loading?: "eager" | "lazy";
};

export function ProductImage({
  src,
  brand,
  productName,
  alt = `${brand} ${productName}`,
  className,
  loading = "lazy",
}: ProductImageProps) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null);

  if (!src || failedSrc === src) {
    return (
      <div
        className={`product-image-fallback ${className ?? ""}`}
        role="img"
        aria-label={`${alt} — image unavailable`}
      >
        <span className="product-image-fallback-mark" aria-hidden="true">
          ◌
        </span>
        <span className="product-image-fallback-brand">{brand}</span>
        <span className="product-image-fallback-name">{productName}</span>
        <span className="product-image-fallback-note">Product image unavailable</span>
      </div>
    );
  }

  return (
    <img
      className={`product-image-media ${className ?? ""}`}
      src={src}
      alt={alt}
      loading={loading}
      decoding="async"
      onError={() => setFailedSrc(src)}
    />
  );
}
