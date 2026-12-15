import { Link, useLocation } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { ArrowUpRight, Download, Github, Menu, X } from "lucide-react";
import { Mascot } from "./brand";
import { product } from "../data/product";

const homeSections = ["features", "demo", "install", "faq"];

/** Which homepage section sits at the middle of the screen, for the active navigation marker. */
function useActiveSection(enabled: boolean) {
  const [active, setActive] = useState<string | null>(null);
  useEffect(() => {
    if (!enabled) {
      setActive(null);
      return;
    }
    const visible = new Set<string>();
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) visible.add(entry.target.id);
          else visible.delete(entry.target.id);
        }
        setActive([...homeSections].reverse().find((id) => visible.has(id)) ?? null);
      },
      { rootMargin: "-45% 0px -54% 0px" },
    );
    for (const id of homeSections) {
      const element = document.getElementById(id);
      if (element) observer.observe(element);
    }
    return () => observer.disconnect();
  }, [enabled]);
  return active;
}

export function Header() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const pathname = useLocation({ select: (location) => location.pathname });
  const section = useActiveSection(pathname === "/");

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const close = () => setOpen(false);
  const current = (on: boolean) =>
    on ? { "aria-current": "true" as const, className: "is-active" } : {};
  const links = (
    <>
      <Link to="/" hash="features" onClick={close} {...current(section === "features")}>
        Features
      </Link>
      <Link to="/" hash="demo" onClick={close} {...current(section === "demo")}>
        Interactive Demo
      </Link>
      <Link
        to="/guide"
        onClick={close}
        {...current(pathname === "/guide" || section === "install")}
      >
        Installation
      </Link>
      <Link to="/" hash="faq" onClick={close} {...current(section === "faq")}>
        FAQ
      </Link>
    </>
  );

  return (
    <header className={`site-header${scrolled || open ? " is-scrolled" : ""}`}>
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <div className="nav-wrap">
        <Link to="/" className="brand" aria-label="Xyran AI home" onClick={close}>
          <img src="/xyran-logo.png" alt="Xyran AI" className="brand-logo" width={36} height={36} />
          <span>
            Xyran<span className="brand-ai"> AI</span>
          </span>
        </Link>
        <nav aria-label="Main navigation" className="main-nav">
          {links}
        </nav>
        <div className="nav-actions">
          <a
            href={product.repo}
            target="_blank"
            rel="noreferrer"
            aria-label="Xyran on GitHub"
            className="icon-link"
          >
            <Github size={21} />
          </a>
          <Link to="/download" className="button primary nav-download" onClick={close}>
            <Download size={17} />
            Download<span className="nav-download-name"> Xyran</span>
          </Link>
          <button
            className="menu-toggle"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            aria-controls="mobile-menu"
            onClick={() => setOpen(!open)}
          >
            {open ? <X size={24} /> : <Menu size={24} />}
          </button>
        </div>
      </div>
      <div id="mobile-menu" className={open ? "mobile-menu is-open" : "mobile-menu"} hidden={!open}>
        <nav aria-label="Mobile navigation">{links}</nav>
        <div className="mobile-menu-foot">
          <Link to="/download" className="button primary" onClick={close}>
            <Download size={18} />
            Download Xyran
          </Link>
          <a href={product.repo} target="_blank" rel="noreferrer" className="button secondary">
            <Github size={18} />
            View on GitHub
          </a>
        </div>
      </div>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer-top">
          <div className="footer-brand">
            <Link to="/" className="brand">
              <img src="/xyran-logo.png" alt="Xyran AI" className="brand-logo" width={36} height={36} />
              <span>
                Xyran<span className="brand-ai"> AI</span>
              </span>
            </Link>
            <p>{product.edition}</p>
            <p className="footer-tagline">Your World. Your AI. Your Adventure.</p>
          </div>
          <nav aria-label="Product">
            <h2>Product</h2>
            <Link to="/" hash="features">
              Features
            </Link>
            <Link to="/" hash="demo">
              Interactive demo
            </Link>
            <Link to="/download">Download</Link>
          </nav>
          <nav aria-label="Documentation">
            <h2>Documentation</h2>
            <Link to="/guide">Installation guide</Link>
            <Link to="/guide" search={{ setup: "repair" }}>
              Repair an installation
            </Link>
            <Link to="/guide" search={{ setup: "repair", step: 1 }}>
              Troubleshooting
            </Link>
            <Link to="/" hash="faq">
              FAQ
            </Link>
          </nav>
          <nav aria-label="Project">
            <h2>Project</h2>
            <a href={product.repo} target="_blank" rel="noreferrer">
              GitHub <ArrowUpRight size={15} />
            </a>
            <a href={`${product.repo}/releases`} target="_blank" rel="noreferrer">
              Release notes <ArrowUpRight size={15} />
            </a>
            <Link to="/privacy">Privacy</Link>
          </nav>
        </div>
        <div className="footer-bottom">
          <span>Built by Shivam Kumar Mahto.</span>
          <span>
            Xyran AI is an independent, unofficial project. Not an official Minecraft product. Not
            approved by or associated with Mojang or Microsoft, and not affiliated with Discord.
          </span>
        </div>
      </div>
    </footer>
  );
}
