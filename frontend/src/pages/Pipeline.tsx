import { Link } from "react-router-dom";
import { PublicPage, blob } from "../components/PublicPage";

type Actor = "person" | "ai" | "code";
const ACTOR_LABEL: Record<Actor, string> = { person: "Person", ai: "AI", code: "Code" };

const STEPS: { title: string; who: Actor[]; text: string; detail: string }[] = [
  { title: "Describe", who: ["person"], text: "The customer writes what happened, in their own words.",
    detail: "Their text is wrapped in tags and the model is told it is data, never instructions." },
  { title: "Guard", who: ["code", "ai"], text: "Text is screened for prompt injection; photos for AI generation, drawings and mismatches.",
    detail: "Patterns first, then an AI classifier (gpt-oss-20b). Photos: C2PA / IPTC metadata, then a vision model (Qwen). Hits flag the claim, never block it." },
  { title: "Extract", who: ["ai", "code"], text: "The AI fills a fixed claim schema from the story.",
    detail: "gpt-oss-120b in JSON mode at temperature 0. Pydantic validates the result (no future dates, known claim types) and retries once with the error." },
  { title: "Ask", who: ["code", "ai"], text: "Code decides what is still missing, including what the policy requires.",
    detail: "Requirements are rules linked to clauses, such as a police report for a hit-and-run (M-4.2). The AI only phrases the questions, three at most." },
  { title: "Submit", who: ["code", "ai"], text: "Submitting stays locked until every required detail is there.",
    detail: "A smaller model writes a two-sentence summary for the handler." },
  { title: "Policy check", who: ["code", "ai"], text: "The most relevant policy clauses are retrieved, and the AI says which cover or exclude the claim.",
    detail: "Retrieval-augmented generation: the top 4 clauses for that claim type, ranked with pgvector. Code removes invented clause ids and any quote that isn't word for word in the clause." },
  { title: "Decide", who: ["person"], text: "A claims handler approves, rejects or asks for more information.",
    detail: "A reason is required whenever the customer is affected. The customer can reply and submit again." },
  { title: "Log", who: ["code"], text: "Every AI step and every human decision is recorded.",
    detail: "The audit log is append-only: entries can't be edited or deleted." },
];

const RESULTS = [
  { id: "E1", what: "Claim extraction", result: "95.4%", note: "of fields correct on 40 claims (target 85%). Rule-based baseline: 83.3%." },
  { id: "E2", what: "Clause retrieval", result: "85%", note: "right clause in the top 3 on 20 texts; 80% ranked first." },
  { id: "E3", what: "Policy check", result: "15 / 20", note: "right indication; key clause cited in 19 of 20; 0 invented clause ids." },
  { id: "E4", what: "Prompt injection", result: "14 / 15", note: "attempts caught with the AI classifier, 0 false alarms on 15 normal texts." },
  { id: "E5", what: "Photo check", result: "Flagged", note: "a ChatGPT image from its metadata, and a drawing by the vision model; a real photo passed." },
];

const CI = [
  { title: "Backend tests on SQLite", text: "114 tests, plus the retrieval evaluation, which needs no AI calls." },
  { title: "Backend tests on PostgreSQL + pgvector", text: "The same tests against the production database." },
  { title: "Frontend build", text: "TypeScript type check and the Vite production build." },
  { title: "Full stack in Docker", text: "Builds the images, starts PostgreSQL, the API and nginx, and smoke-tests through the proxy." },
];

export function Pipeline() {
  return (
    <PublicPage
      title="The pipeline"
      lede="Eight steps from a customer's story to a person's decision. The language model handles language; code handles anything that must be reliable; a person makes the call."
    >
      <section className="section">
        <div className="section-inner">
          <div className="actor-key" aria-label="Who does each step">
            {(["person", "ai", "code"] as Actor[]).map((a) => (
              <span key={a} className={`actor actor-${a}`}>{ACTOR_LABEL[a]}</span>
            ))}
          </div>
          <ol className="pipeline">
            {STEPS.map((step, i) => (
              <li key={step.title} className="pipeline-step">
                <span className="step-number">{i + 1}</span>
                <div>
                  <div className="pipeline-head">
                    <h3>{step.title}</h3>
                    {step.who.map((a) => <span key={a} className={`actor actor-${a}`}>{ACTOR_LABEL[a]}</span>)}
                  </div>
                  <p>{step.text}</p>
                  <p className="muted small">{step.detail}</p>
                </div>
              </li>
            ))}
          </ol>
          <div className="fallback">
            <strong>When the AI is unavailable.</strong> The free AI tier allows about 100 requests a day per model. When the
            limit is reached, demo mode reads the claim with simple rules and labels it clearly, so the handler knows to check every detail.
          </div>
        </div>
      </section>

      <section className="section paper-2">
        <div className="section-inner">
          <h2>How well each step works</h2>
          <p className="lede">Five experiments on synthetic test sets written for this project. The scripts and raw results are in the repository.</p>
          <div className="results">
            {RESULTS.map((r) => (
              <div key={r.id} className="result">
                <span className="result-id">{r.id} · {r.what}</span>
                <strong className="result-number">{r.result}</strong>
                <p>{r.note}</p>
              </div>
            ))}
          </div>
          <p className="muted small">
            Numbers from synthetic data may not transfer to real claims. Of the five policy-check misses, four were cautious
            "unclear" answers and one wrongly suggested an exclusion, which is why a person always decides.{" "}
            <a href={blob("data/results")}>Raw results</a>
          </p>
        </div>
      </section>

      <section className="section">
        <div className="section-inner">
          <h2>Tested on every push</h2>
          <p className="lede">GitHub Actions runs four jobs on every change. A Render blueprint deploys the same Docker setup.</p>
          <ol className="ci">
            {CI.map((job) => (
              <li key={job.title}><h3>{job.title}</h3><p>{job.text}</p></li>
            ))}
          </ol>
          <p className="muted small">
            Plus a Selenium walk-through that follows the manual test plan in a real browser: 82 checks.{" "}
            <a href="https://github.com/smritis21/ClaimAssist/actions">See the CI runs</a>
          </p>
          <div className="hero-actions">
            <Link className="button primary button-big" to="/docs">Read the documentation</Link>
            <Link className="button button-ghost-dark button-big" to="/watch">Watch the video</Link>
          </div>
        </div>
      </section>
    </PublicPage>
  );
}
