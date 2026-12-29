import { Link } from "react-router-dom";
import { PublicPage } from "../components/PublicPage";

const CHAPTERS = [
  { at: 0, label: "Claims at scale", text: "What Europe's insurers pay out every day" },
  { at: 11, label: "Slow claims", text: "Why waiting costs insurers their customers" },
  { at: 25, label: "Fraud", text: "Confirmed fraud cases, and AI-made evidence" },
  { at: 37, label: "The customer's side", text: "A story in their own words becomes a complete claim" },
  { at: 49, label: "The handler's side", text: "Verified policy quotes and fraud flags" },
  { at: 63, label: "People decide", text: "The AI suggests; every step is logged" },
  { at: 69, label: "The opportunity", text: "Lower claims costs with digital handling" },
  { at: 78, label: "Where it stands", text: "A working prototype, tested and measured" },
];

const SOURCES = [
  { name: "Insurance Europe, European Insurance in Figures (2020 data)", url: "https://www.insuranceeurope.eu" },
  { name: "Accenture, Why AI in insurance claims and underwriting (2022)", url: "https://www.accenture.com" },
  { name: "J.D. Power, U.S. Auto Claims Satisfaction Study (2024)", url: "https://www.jdpower.com" },
  { name: "Verbond van Verzekeraars, fraud figures 2025", url: "https://www.verzekeraars.nl/" },
  { name: "McKinsey & Company, Claims in the digital age", url: "https://www.mckinsey.com" },
];

const mmss = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

export function Watch() {
  const jump = (seconds: number) => {
    const video = document.getElementById("pitch") as HTMLVideoElement | null;
    if (!video) return;
    video.currentTime = seconds;
    void video.play();
  };
  return (
    <PublicPage
      title="ClaimAssist in 98 seconds"
      lede="The problem with insurance claims today, and how ClaimAssist lets AI do the paperwork while a person makes every decision."
    >
      <section className="section watch">
        <div className="section-inner watch-grid">
          <video id="pitch" className="pitch-video" controls preload="metadata" poster="/media/pitch-poster.jpg">
            <source src="/media/claimassist-pitch.mp4" type="video/mp4" />
            Your browser can't play this video. <a href="/media/claimassist-pitch.mp4">Download it</a> instead.
          </video>
          <div>
            <h2>Chapters</h2>
            <ol className="chapters">
              {CHAPTERS.map((c) => (
                <li key={c.at}>
                  <button type="button" onClick={() => jump(c.at)}>
                    <span className="chapter-time">{mmss(c.at)}</span>
                    <span><strong>{c.label}</strong><br /><span className="muted">{c.text}</span></span>
                  </button>
                </li>
              ))}
            </ol>
            <p className="muted small">
              The market figures come from published sources, listed below. ClaimAssist's own results are from synthetic test claims.
            </p>
          </div>
        </div>
      </section>

      <section className="section paper-2">
        <div className="section-inner two-col">
          <div>
            <h2>Sources for the figures</h2>
            <ul className="link-list">
              {SOURCES.map((s) => (
                <li key={s.name}><a href={s.url}>{s.name}</a></li>
              ))}
            </ul>
          </div>
          <div>
            <h2>See it for yourself</h2>
            <p>Read how each step works and how it was tested, or try the app with the demo accounts.</p>
            <div className="hero-actions">
              <Link className="button primary button-big" to="/pipeline">See the pipeline</Link>
              <Link className="button button-ghost-dark button-big" to="/signup">Try ClaimAssist</Link>
            </div>
          </div>
        </div>
      </section>
    </PublicPage>
  );
}
