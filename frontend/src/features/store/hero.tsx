"use client";
import { useState } from "react";
import Link from "next/link";
import Image from "next/image";
import { ArrowLeft, ArrowRight, ArrowUpRight } from "lucide-react";
import { art } from "@/lib/store";
import type { Product } from "@/lib/types";

const slides = [
  {
    image: "ember",
    label: "New arrival",
    lines: ["Sound in", "full color"],
    alt: "Tangerine over-ear wireless headphones",
  },
  {
    image: "focus",
    label: "In focus",
    lines: ["Frame the", "everyday"],
    alt: "Silver mirrorless camera",
  },
  {
    image: "pack",
    label: "On the go",
    lines: ["Made to", "move"],
    alt: "Black roll-top backpack",
  },
];
export function Hero({ items }: { items: Product[] }) {
  const [index, setIndex] = useState(0);
  const slide = slides[index];
  const product = items.find((p) => art(p) === slide.image);
  return (
    <section
      className={"hero " + slide.image}
      aria-label="Featured collections"
      aria-roledescription="carousel"
    >
      <Image
        key={slide.image}
        src={"/images/" + slide.image + ".webp"}
        alt={slide.alt}
        width={slide.image === "ember" ? 1536 : 418}
        height={slide.image === "ember" ? 1024 : 418}
        className="hero-photo"
        unoptimized
        loading="eager"
        fetchPriority="high"
      />
      <div className="hero-copy" aria-live="polite">
        <div className="eyebrow">
          {product ? slide.label : "Forma collection"}
        </div>
        <h1>
          {slide.lines[0]}
          <br />
          {slide.lines[1]}
          <span>.</span>
        </h1>
        {product && <p>{product.name}</p>}
        <Link
          className="primary"
          href={product ? "/products/" + product.id : "#products"}
        >
          Shop now <ArrowUpRight size={19} />
        </Link>
      </div>
      <div className="indicators">
        {slides.map((s, i) => (
          <button
            key={s.image}
            aria-label={"Show slide " + (i + 1)}
            aria-pressed={index === i}
            onClick={() => setIndex(i)}
          />
        ))}
      </div>
      <div className="slide-buttons">
        <button
          aria-label="Previous slide"
          className="icon"
          onClick={() => setIndex((index + slides.length - 1) % slides.length)}
        >
          <ArrowLeft />
        </button>
        <button
          aria-label="Next slide"
          className="icon"
          onClick={() => setIndex((index + 1) % slides.length)}
        >
          <ArrowRight />
        </button>
      </div>
    </section>
  );
}
