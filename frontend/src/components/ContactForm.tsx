import { useState, type FormEvent } from "react";
import { api, ApiError } from "../lib/api";

const EMPTY = { name: "", email: "", subject: "", message: "", website: "" };

export default function ContactForm() {
  const [form, setForm] = useState(EMPTY);
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [error, setError] = useState("");

  const set = (k: keyof typeof EMPTY) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setState("sending");
    try {
      await api("/api/contact", { method: "POST", body: form });
      setState("sent");
      setForm(EMPTY);
    } catch (err) {
      setState("error");
      setError(
        err instanceof ApiError && err.status === 429
          ? "Thanks for the enthusiasm! Too many messages from your network, please try again later."
          : err instanceof Error
            ? err.message
            : "Could not send your message.",
      );
    }
  }

  if (state === "sent") {
    return (
      <div className="alert success" role="status">
        Thanks! Your message is on its way. I&apos;ll get back to you soon.{" "}
        <button className="btn small ghost" onClick={() => setState("idle")}>
          Send another
        </button>
      </div>
    );
  }

  return (
    <form className="form-grid" onSubmit={submit}>
      <label className="field">
        <span>Name</span>
        <input className="input" required maxLength={80} value={form.name} onChange={set("name")} autoComplete="name" />
      </label>
      <label className="field">
        <span>Email</span>
        <input className="input" type="email" required maxLength={200} value={form.email} onChange={set("email")} autoComplete="email" />
      </label>
      <label className="field full">
        <span>Subject (optional)</span>
        <input className="input" maxLength={150} value={form.subject} onChange={set("subject")} />
      </label>
      <label className="field full">
        <span>Message</span>
        <textarea className="input" required minLength={10} maxLength={5000} value={form.message} onChange={set("message")} />
      </label>
      {/* Spam trap: hidden from people, irresistible to bots. */}
      <div aria-hidden="true" style={{ position: "absolute", left: "-9999px" }}>
        <label>
          Website
          <input tabIndex={-1} autoComplete="off" value={form.website} onChange={set("website")} />
        </label>
      </div>
      {state === "error" && (
        <div className="alert error full" role="alert">
          {error}
        </div>
      )}
      <div className="full">
        <button className="btn primary" disabled={state === "sending"}>
          {state === "sending" ? "Sending…" : "Send message"}
        </button>
      </div>
    </form>
  );
}
