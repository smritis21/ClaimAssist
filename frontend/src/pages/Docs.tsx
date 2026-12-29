import { PublicPage, blob, raw } from "../components/PublicPage";

const DOCS = [
  { title: "Project documentation", text: "Motivation, related work, methodology, C4 diagrams, user stories, wireframes, results and future work. 35 pages.",
    links: [{ label: "Read the PDF", href: blob("docs/ClaimAssist_Documentation.pdf") }, { label: "Download Word", href: raw("docs/ClaimAssist_Documentation.docx") }] },
  { title: "README", text: "What ClaimAssist does, how it works, the results and how to run it.",
    links: [{ label: "Read on GitHub", href: blob("README.md") }] },
  { title: "Manual test plan", text: "Every check, step by step, that the Selenium walk-through also runs in a browser.",
    links: [{ label: "Read on GitHub", href: blob("docs/MANUAL_TEST_PLAN.md") }] },
  { title: "Deployment guide", text: "Deploying to Render with the blueprint, and every setting explained.",
    links: [{ label: "Read on GitHub", href: blob("docs/DEPLOYMENT.md") }] },
  { title: "Evaluation data", text: "The synthetic test claims, policy texts and the saved results of each experiment.",
    links: [{ label: "Test sets", href: blob("data/test_claims") }, { label: "Results", href: blob("data/results") }] },
];

export function Docs() {
  return (
    <PublicPage
      title="Docs"
      lede="Everything about how ClaimAssist was designed, built and tested. All data is synthetic."
    >
      <section className="section">
        <div className="section-inner">
          <ul className="doc-cards">
            {DOCS.map((d) => (
              <li key={d.title}>
                <h3>{d.title}</h3>
                <p>{d.text}</p>
                <div className="doc-links">
                  {d.links.map((l) => <a key={l.label} href={l.href}>{l.label}</a>)}
                </div>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="section paper-2">
        <div className="section-inner">
          <h2>Architecture</h2>
          <p className="lede">Documented with the C4 model in Miro: first the system and who uses it, then its building blocks.</p>
          <figure className="diagram">
            <a href="/media/c4-context.png"><img src="/media/c4-context.png" alt="C4 level 1: policyholders, claims handlers and admins use ClaimAssist, which uses the Groq LLM API; an insurer core system is future scope" /></a>
            <figcaption>Level 1, system context</figcaption>
          </figure>
          <figure className="diagram">
            <a href="/media/c4-containers.png"><img src="/media/c4-containers.png" alt="C4 level 2: a React web application, a FastAPI backend, PostgreSQL with pgvector, and file storage for photos; only the backend calls the LLM API" /></a>
            <figcaption>Level 2, containers. Select the diagram to open it full size.</figcaption>
          </figure>
        </div>
      </section>

      <section className="section">
        <div className="section-inner">
          <h2>Run it yourself</h2>
          <p className="lede">With Docker, after adding a Groq API key to <code>backend/.env</code>:</p>
          <pre className="code-block"><code>{`git clone https://github.com/smritis21/ClaimAssist
cd ClaimAssist
cp backend/.env.example backend/.env
docker compose up --build`}</code></pre>
          <p>The app runs at <code>http://localhost:8080</code>. Demo accounts use the password <code>claimassist-demo</code>:
            <code> policyholder@claimassist.test</code>, <code>handler@claimassist.test</code> and <code>admin@claimassist.test</code>.</p>
        </div>
      </section>
    </PublicPage>
  );
}
