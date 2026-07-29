"use client";

import { ChangeEvent, FormEvent, useEffect, useMemo, useRef, useState } from "react";

type Bucket = {
  id: string;
  name: string;
  color: string;
  icon: string;
  limit: number;
};

type LedgerTransaction = {
  id: string;
  date: string;
  merchant: string;
  amount: number;
  bucketId: string;
  confidence: number;
  sourceFile: string;
  adjusted: boolean;
  learned: boolean;
};

type LearningRule = {
  id: string;
  matcher: string;
  bucketId: string;
  createdAt: string;
  timesApplied: number;
};

type StatementImport = {
  id: string;
  name: string;
  pages: number;
  transactionCount: number;
  createdAt: string;
  usedLocalModel: boolean;
};

type LocalModelSettings = {
  id: string;
  endpoint: string;
  model: string;
};

type ParsedRow = {
  date: string;
  merchant: string;
  amount: number;
};

type AiAssignment = {
  merchant: string;
  category: string;
  confidence: number;
};

const databaseName = "clarity-local-ledger";
const databaseVersion = 1;
const defaultSettings: LocalModelSettings = {
  id: "local-model",
  endpoint: "http://127.0.0.1:11434",
  model: "qwen2.5:3b",
};

const defaultBuckets: Bucket[] = [
  { id: "groceries", name: "Groceries", color: "#5e62d9", icon: "⌁", limit: 650 },
  { id: "dining", name: "Dining out", color: "#e58d55", icon: "◒", limit: 260 },
  { id: "transport", name: "Transport", color: "#35a887", icon: "↗", limit: 320 },
  { id: "bills", name: "Bills & utilities", color: "#438cc7", icon: "◌", limit: 520 },
  { id: "shopping", name: "Shopping", color: "#cc6f9b", icon: "✦", limit: 280 },
  { id: "subscriptions", name: "Subscriptions", color: "#8b72d8", icon: "∞", limit: 110 },
  { id: "travel", name: "Travel", color: "#4eacae", icon: "⌂", limit: 250 },
  { id: "other", name: "Other", color: "#8d8991", icon: "···", limit: 180 },
];

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

const preciseMoney = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
});

function requestToPromise<T>(request: IDBRequest<T>) {
  return new Promise<T>((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function transactionDone(transaction: IDBTransaction) {
  return new Promise<void>((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(transaction.error);
    transaction.onabort = () => reject(transaction.error);
  });
}

function openDatabase() {
  return new Promise<IDBDatabase>((resolve, reject) => {
    const request = window.indexedDB.open(databaseName, databaseVersion);
    request.onerror = () => reject(request.error);
    request.onupgradeneeded = () => {
      const database = request.result;
      ["buckets", "transactions", "rules", "imports", "settings"].forEach((store) => {
        if (!database.objectStoreNames.contains(store)) database.createObjectStore(store, { keyPath: "id" });
      });
    };
    request.onsuccess = () => resolve(request.result);
  });
}

async function readAll<T>(store: string) {
  const database = await openDatabase();
  const transaction = database.transaction(store, "readonly");
  const result = await requestToPromise(transaction.objectStore(store).getAll());
  database.close();
  return result as T[];
}

async function saveOne<T extends { id: string }>(store: string, value: T) {
  const database = await openDatabase();
  const transaction = database.transaction(store, "readwrite");
  transaction.objectStore(store).put(value);
  await transactionDone(transaction);
  database.close();
}

async function replaceAll<T extends { id: string }>(store: string, values: T[]) {
  const database = await openDatabase();
  const transaction = database.transaction(store, "readwrite");
  const objectStore = transaction.objectStore(store);
  objectStore.clear();
  values.forEach((value) => objectStore.put(value));
  await transactionDone(transaction);
  database.close();
}

async function removeOne(store: string, id: string) {
  const database = await openDatabase();
  const transaction = database.transaction(store, "readwrite");
  transaction.objectStore(store).delete(id);
  await transactionDone(transaction);
  database.close();
}

function normaliseMerchant(merchant: string) {
  return merchant
    .toLowerCase()
    .replace(/[0-9#*]+/g, " ")
    .replace(/[^a-z& ]/g, " ")
    .replace(/\b(online|store|pos|purchase|debit|visa|card)\b/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .split(" ")
    .slice(0, 4)
    .join(" ");
}

function parseAmount(value: string, creditMarker = "") {
  const isNegative = value.includes("(") || value.includes("-") || /CR|CREDIT|PAYMENT|REFUND/i.test(creditMarker);
  const cleaned = value.replace(/[$,()\s-]/g, "");
  const amount = Number.parseFloat(cleaned);
  return Number.isFinite(amount) ? (isNegative ? -amount : amount) : 0;
}

function normalizeDate(value: string) {
  const currentYear = new Date().getFullYear();
  const numeric = value.match(/^(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?$/);
  if (numeric) {
    const month = numeric[1].padStart(2, "0");
    const day = numeric[2].padStart(2, "0");
    const rawYear = numeric[3] ? Number(numeric[3]) : currentYear;
    const year = rawYear < 100 ? 2000 + rawYear : rawYear;
    return `${year}-${month}-${day}`;
  }
  const dated = new Date(`${value} ${currentYear}`);
  return Number.isNaN(dated.getTime()) ? value : dated.toISOString().slice(0, 10);
}

function parseStatementRows(text: string): ParsedRow[] {
  const rows = text
    .split(/\r?\n/)
    .map((line) => line.replace(/\s+/g, " ").trim())
    .flatMap((line) => {
      const dateMatch = line.match(/^(\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2})\s+/i);
      const amountMatch = line.match(/(\(?-?\$?[\d,]+\.\d{2}\)?)(?:\s+(CR|DR|CREDIT|DEBIT))?\s*$/i);
      if (!dateMatch || !amountMatch || amountMatch.index === undefined) return [];

      const merchant = line.slice(dateMatch[0].length, amountMatch.index).trim().replace(/\s{2,}/g, " ");
      if (!merchant || /(?:opening balance|closing balance|total new balance|payment due)/i.test(merchant)) return [];

      return [{
        date: normalizeDate(dateMatch[1]),
        merchant,
        amount: parseAmount(amountMatch[1], amountMatch[2] ?? ""),
      }];
    });

  return rows.filter((row, index) => rows.findIndex((candidate) => `${candidate.date}|${candidate.merchant}|${candidate.amount}` === `${row.date}|${row.merchant}|${row.amount}`) === index).slice(0, 250);
}

function fallbackBucket(merchant: string, buckets: Bucket[]) {
  const text = merchant.toLowerCase();
  const lookup: Record<string, string[]> = {
    groceries: ["market", "grocery", "whole foods", "trader", "kroger", "aldi", "costco"],
    dining: ["coffee", "cafe", "restaurant", "pizza", "grill", "bar", "doordash", "uber eats"],
    transport: ["uber", "lyft", "shell", "exxon", "transit", "parking", "metro", "gas"],
    bills: ["electric", "water", "internet", "mobile", "insurance", "utility"],
    shopping: ["amazon", "target", "walmart", "nike", "apple", "etsy"],
    subscriptions: ["netflix", "spotify", "hulu", "google", "icloud", "adobe", "membership"],
    travel: ["airlines", "hotel", "airbnb", "marriott", "delta", "united"],
  };
  const bucket = Object.entries(lookup).find(([, keywords]) => keywords.some((keyword) => text.includes(keyword)))?.[0];
  return buckets.some((item) => item.id === bucket) ? bucket! : buckets.find((item) => item.id === "other")?.id ?? buckets[0]?.id ?? "other";
}

function matchingRule(rules: LearningRule[], merchant: string) {
  const normalized = normaliseMerchant(merchant);
  return rules.find((rule) => normalized.includes(rule.matcher) || rule.matcher.includes(normalized));
}

async function extractPdfText(file: File) {
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/legacy/build/pdf.worker.min.mjs", import.meta.url).toString();
  const document = await pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) }).promise;
  const pages: string[] = [];

  for (let pageNumber = 1; pageNumber <= document.numPages; pageNumber += 1) {
    const page = await document.getPage(pageNumber);
    const content = await page.getTextContent();
    pages.push(content.items.map((item) => ("str" in item ? item.str : "")).filter(Boolean).join(" "));
  }

  return { text: pages.join("\n"), pages: document.numPages };
}

async function askLocalModel(rows: ParsedRow[], buckets: Bucket[], rules: LearningRule[], settings: LocalModelSettings) {
  const endpoint = settings.endpoint.replace(/\/$/, "");
  const categories = buckets.map((bucket) => bucket.name).join(", ");
  const learnedRules = rules.map((rule) => `${rule.matcher} => ${buckets.find((bucket) => bucket.id === rule.bucketId)?.name ?? "Other"}`).join("; ") || "None";
  const statementRows = rows.map((row, index) => `${index + 1}. ${row.date} | ${row.merchant} | ${row.amount.toFixed(2)}`).join("\n");
  const prompt = `You are a private, local budgeting assistant. Categorize every credit card statement row below. Use only these categories: ${categories}. Known user corrections: ${learnedRules}. Return JSON only in exactly this shape: {"assignments":[{"merchant":"exact merchant text","category":"one allowed category","confidence":0.0}]}.\n\nStatement rows:\n${statementRows}`;

  const response = await fetch(`${endpoint}/api/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model: settings.model, prompt, format: "json", stream: false, options: { temperature: 0 } }),
  });
  if (!response.ok) throw new Error(`Local model returned ${response.status}`);

  const body = await response.json() as { response?: string };
  if (!body.response) throw new Error("Local model did not return categories");
  const parsed = JSON.parse(body.response) as { assignments?: AiAssignment[] };
  return parsed.assignments ?? [];
}

async function probeLocalModel(settings: LocalModelSettings) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 4000);
  try {
    const response = await fetch(`${settings.endpoint.replace(/\/$/, "")}/api/tags`, { signal: controller.signal });
    if (!response.ok) return false;
    const body = await response.json() as { models?: Array<{ name?: string }> };
    return body.models?.some((model) => model.name === settings.model || model.name?.startsWith(`${settings.model}:`)) ?? false;
  } catch {
    return false;
  } finally {
    window.clearTimeout(timeout);
  }
}

function formattedDate(date: string) {
  const parsed = new Date(`${date}T12:00:00`);
  return Number.isNaN(parsed.getTime()) ? date : new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" }).format(parsed);
}

export default function Home() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [buckets, setBuckets] = useState<Bucket[]>(defaultBuckets);
  const [transactions, setTransactions] = useState<LedgerTransaction[]>([]);
  const [rules, setRules] = useState<LearningRule[]>([]);
  const [imports, setImports] = useState<StatementImport[]>([]);
  const [settings, setSettings] = useState<LocalModelSettings>(defaultSettings);
  const [activeTab, setActiveTab] = useState("Dashboard");
  const [ready, setReady] = useState(false);
  const [modelStatus, setModelStatus] = useState<"checking" | "ready" | "offline">("checking");
  const [processState, setProcessState] = useState<"idle" | "reading" | "parsing" | "classifying" | "complete" | "error">("idle");
  const [processMessage, setProcessMessage] = useState("Upload a statement to begin.");
  const [notice, setNotice] = useState("");
  const [newBucketName, setNewBucketName] = useState("");

  useEffect(() => {
    const load = async () => {
      const [storedBuckets, storedTransactions, storedRules, storedImports, storedSettings] = await Promise.all([
        readAll<Bucket>("buckets"),
        readAll<LedgerTransaction>("transactions"),
        readAll<LearningRule>("rules"),
        readAll<StatementImport>("imports"),
        readAll<LocalModelSettings>("settings"),
      ]);
      const activeBuckets = storedBuckets.length ? storedBuckets : defaultBuckets;
      const activeSettings = storedSettings[0] ?? defaultSettings;
      if (!storedBuckets.length) await replaceAll("buckets", defaultBuckets);
      if (!storedSettings.length) await saveOne("settings", defaultSettings);
      setBuckets(activeBuckets);
      setTransactions(storedTransactions.sort((a, b) => b.date.localeCompare(a.date)));
      setRules(storedRules.sort((a, b) => b.createdAt.localeCompare(a.createdAt)));
      setImports(storedImports.sort((a, b) => b.createdAt.localeCompare(a.createdAt)));
      setSettings(activeSettings);
      setReady(true);
      setModelStatus((await probeLocalModel(activeSettings)) ? "ready" : "offline");
    };
    void load();
  }, []);

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(""), 3000);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const spending = useMemo(() => buckets.map((bucket) => ({ ...bucket, spent: transactions.filter((transaction) => transaction.bucketId === bucket.id).reduce((sum, transaction) => sum + transaction.amount, 0) })), [buckets, transactions]);
  const totalSpent = spending.reduce((sum, bucket) => sum + Math.max(0, bucket.spent), 0);
  const planned = buckets.reduce((sum, bucket) => sum + bucket.limit, 0);
  const categorizedCount = transactions.filter((transaction) => transaction.bucketId !== "other").length;
  const monthName = new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" }).format(new Date());

  const checkModel = async () => {
    setModelStatus("checking");
    const available = await probeLocalModel(settings);
    setModelStatus(available ? "ready" : "offline");
    setNotice(available ? `${settings.model} is ready on your device` : "Couldn’t reach that local model yet");
  };

  const updateBudget = (id: string, value: string) => {
    const limit = Math.max(0, Number(value) || 0);
    const next = buckets.map((bucket) => bucket.id === id ? { ...bucket, limit } : bucket);
    setBuckets(next);
    const changed = next.find((bucket) => bucket.id === id);
    if (changed) void saveOne("buckets", changed);
  };

  const addBucket = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = newBucketName.trim();
    if (!name) return;
    const palette = ["#6684d9", "#df7f8d", "#49a889", "#d58b55"];
    const bucket: Bucket = { id: `${normaliseMerchant(name).replace(/ /g, "-")}-${Date.now()}`, name, color: palette[buckets.length % palette.length], icon: "✦", limit: 150 };
    setBuckets((current) => [...current, bucket]);
    void saveOne("buckets", bucket);
    setNewBucketName("");
    setNotice(`${name} is ready for transactions`);
  };

  const updateTransactionBucket = (transactionId: string, bucketId: string) => {
    const target = transactions.find((transaction) => transaction.id === transactionId);
    if (!target || target.bucketId === bucketId) return;
    const updatedTransaction = { ...target, bucketId, confidence: 1, adjusted: true, learned: true };
    const nextTransactions = transactions.map((transaction) => transaction.id === transactionId ? updatedTransaction : transaction);
    const matcher = normaliseMerchant(target.merchant);
    const existingRule = rules.find((rule) => rule.matcher === matcher);
    const updatedRule: LearningRule = existingRule
      ? { ...existingRule, bucketId, timesApplied: existingRule.timesApplied + 1 }
      : { id: `rule-${Date.now()}`, matcher, bucketId, createdAt: new Date().toISOString(), timesApplied: 1 };
    const nextRules = existingRule ? rules.map((rule) => rule.id === existingRule.id ? updatedRule : rule) : [updatedRule, ...rules];

    setTransactions(nextTransactions);
    setRules(nextRules);
    void saveOne("transactions", updatedTransaction);
    void saveOne("rules", updatedRule);
    setNotice(`Saved a local rule for ${target.merchant}`);
  };

  const deleteRule = (id: string) => {
    setRules((current) => current.filter((rule) => rule.id !== id));
    void removeOne("rules", id);
  };

  const handlePdf = async (file: File) => {
    if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
      setProcessState("error");
      setProcessMessage("Choose a PDF credit-card statement.");
      return;
    }
    setProcessState("reading");
    setProcessMessage(`Reading ${file.name} locally…`);

    try {
      const extracted = await extractPdfText(file);
      setProcessState("parsing");
      setProcessMessage("Detecting statement rows…");
      const rows = parseStatementRows(extracted.text);
      if (!rows.length) throw new Error("No transaction rows were detected. Try a text-based statement PDF or review its layout.");

      let assignments: AiAssignment[] = [];
      let usedLocalModel = false;
      setProcessState("classifying");
      if (modelStatus === "ready") {
        setProcessMessage(`Sorting ${rows.length} transactions with ${settings.model}…`);
        try {
          assignments = await askLocalModel(rows, buckets, rules, settings);
          usedLocalModel = true;
        } catch {
          setProcessMessage("The local model didn’t respond, so Clarity used your saved rules and offline matching.");
        }
      } else {
        setProcessMessage("Using your saved rules and offline matching. Connect Ollama for local AI sorting.");
      }

      const assignmentsByMerchant = new Map(assignments.map((assignment) => [normaliseMerchant(assignment.merchant), assignment]));
      const newTransactions: LedgerTransaction[] = rows.map((row, index) => {
        const rule = matchingRule(rules, row.merchant);
        const assignment = assignmentsByMerchant.get(normaliseMerchant(row.merchant));
        const selectedBucket = rule?.bucketId ?? buckets.find((bucket) => bucket.name.toLowerCase() === assignment?.category?.toLowerCase())?.id ?? fallbackBucket(row.merchant, buckets);
        return {
          id: `${file.name}-${index}-${row.date}-${normaliseMerchant(row.merchant)}`,
          ...row,
          bucketId: selectedBucket,
          confidence: rule ? 1 : Math.max(0.42, Math.min(0.98, Number(assignment?.confidence) || (usedLocalModel ? 0.74 : 0.56))),
          sourceFile: file.name,
          adjusted: false,
          learned: Boolean(rule),
        };
      });
      const combined = [...transactions.filter((transaction) => transaction.sourceFile !== file.name), ...newTransactions].sort((a, b) => b.date.localeCompare(a.date));
      const imported: StatementImport = { id: `import-${file.name}`, name: file.name, pages: extracted.pages, transactionCount: newTransactions.length, createdAt: new Date().toISOString(), usedLocalModel };
      const nextImports = [imported, ...imports.filter((item) => item.id !== imported.id)].sort((a, b) => b.createdAt.localeCompare(a.createdAt));

      setTransactions(combined);
      setImports(nextImports);
      setProcessState("complete");
      setProcessMessage(`${newTransactions.length} transactions are ready for review.`);
      setNotice(usedLocalModel ? "Statement sorted with your local model" : "Statement added with local matching");
      await Promise.all([replaceAll("transactions", combined), replaceAll("imports", nextImports)]);
    } catch (error) {
      setProcessState("error");
      setProcessMessage(error instanceof Error ? error.message : "The statement could not be processed.");
    }
  };

  const handleUpload = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) void handlePdf(file);
    event.target.value = "";
  };

  const saveSettings = async () => {
    await saveOne("settings", settings);
    await checkModel();
  };

  const tabCopy: Record<string, { eyebrow: string; title: string; body: string }> = {
    Dashboard: { eyebrow: "LOCAL SPENDING WORKSPACE", title: "Your statement-powered plan.", body: "Upload a PDF, review the categories, and let your corrections guide the next import." },
    Imports: { eyebrow: "STATEMENT INBOX", title: "Bring in a statement.", body: "PDF text is read in your browser. The original document is not sent to a cloud service." },
    Learning: { eyebrow: "LOCAL LEARNING", title: "Corrections become rules.", body: "Every manual category change can be reused when the same merchant appears later." },
    "Local AI": { eyebrow: "PRIVATE ENGINE", title: "Your model, on your machine.", body: "Clarity talks directly to a local Ollama endpoint and keeps statement content on this device." },
  };

  const copy = tabCopy[activeTab];

  if (!ready) {
    return <main className="loading-shell"><span className="pulse-dot" /> Opening your local ledger…</main>;
  }

  return (
    <main className="ledger-app">
      <aside className="side-rail" aria-label="Clarity navigation">
        <div>
          <a className="brand" href="#dashboard"><span className="brand-glyph">C</span><span>clarity</span></a>
          <p className="workspace-label">PRIVATE WORKSPACE</p>
          <nav className="navigation">
            {[
              ["Dashboard", "⌁"],
              ["Imports", "⇩"],
              ["Learning", "✦"],
              ["Local AI", "◌"],
            ].map(([label, glyph]) => <button key={label} className={activeTab === label ? "nav-link selected" : "nav-link"} onClick={() => setActiveTab(label)}><span>{glyph}</span>{label}</button>)}
          </nav>
        </div>
        <div className="rail-bottom">
          <div className="privacy-card"><span>⌂</span><div><strong>Device-only data</strong><small>Statements stay local</small></div></div>
          <button className="nav-link" onClick={() => setActiveTab("Local AI")}><span>⚙</span> Settings</button>
        </div>
      </aside>

      <section className="main-canvas" id="dashboard">
        <header className="app-header">
          <div className="crumb"><span className={modelStatus === "ready" ? "status-dot online" : "status-dot"} /><span>{modelStatus === "ready" ? `${settings.model} connected` : "Local model offline"}</span></div>
          <div className="header-actions"><span className="local-pill">LOCAL ONLY</span><button className="avatar-button" aria-label="Account">AK</button></div>
        </header>

        <section className="intro-row">
          <div><p className="eyebrow">{copy.eyebrow}</p><h1>{copy.title}</h1><p>{copy.body}</p></div>
          <button className="upload-button" onClick={() => inputRef.current?.click()}><span>+</span> Upload statement</button>
          <input ref={inputRef} type="file" accept="application/pdf,.pdf" onChange={handleUpload} hidden />
        </section>

        {activeTab === "Dashboard" && <>
          <section className="ingest-strip" aria-live="polite">
            <div className={`process-orb ${processState}`}><span>{processState === "complete" ? "✓" : processState === "error" ? "!" : processState === "idle" ? "⇩" : "…"}</span></div>
            <div><strong>{processState === "idle" ? "Start with a PDF statement" : processState === "complete" ? "Statement ready to review" : processState === "error" ? "Import needs attention" : "Processing locally"}</strong><p>{processMessage}</p></div>
            <button className="text-action" onClick={() => inputRef.current?.click()}>{transactions.length ? "Import another" : "Choose PDF"} <span>→</span></button>
          </section>

          {transactions.length ? <>
            <section className="summary-row" aria-label="Current spending summary">
              <article className="summary-tile"><p>Spending in {monthName}</p><h2>{money.format(totalSpent)}</h2><span>{transactions.length} transactions imported</span></article>
              <article className="summary-tile"><p>Left in your plan</p><h2 className={planned - totalSpent < 0 ? "negative" : ""}>{money.format(planned - totalSpent)}</h2><span>of {money.format(planned)} budgeted</span></article>
              <article className="summary-tile confidence-tile"><p>Ready for review</p><h2>{Math.round((categorizedCount / Math.max(transactions.length, 1)) * 100)}%</h2><span>categorized beyond “Other”</span><div className="meter"><i style={{ width: `${(categorizedCount / Math.max(transactions.length, 1)) * 100}%` }} /></div></article>
            </section>

            <section className="content-section"><div className="section-title"><div><h2>Budget buckets</h2><p>Imported spending rolls up here. Edit a limit anytime.</p></div><form className="new-bucket" onSubmit={addBucket}><input value={newBucketName} onChange={(event) => setNewBucketName(event.target.value)} placeholder="New bucket" aria-label="New budget bucket" /><button type="submit">Add</button></form></div>
              <div className="bucket-grid">
                {spending.map((bucket) => {
                  const ratio = bucket.limit ? Math.max(0, Math.min(100, (Math.max(0, bucket.spent) / bucket.limit) * 100)) : 0;
                  return <article className="bucket-card" key={bucket.id}><div className="bucket-card-head"><span className="bucket-icon" style={{ color: bucket.color, backgroundColor: `${bucket.color}18` }}>{bucket.icon}</span><span>{bucket.spent > bucket.limit ? "Over plan" : "In plan"}</span></div><h3>{bucket.name}</h3><div className="bucket-number"><strong>{money.format(bucket.spent)}</strong><small>spent</small></div><div className="progress"><i style={{ width: `${ratio}%`, background: bucket.color }} /></div><div className="bucket-foot"><span>{bucket.spent > bucket.limit ? `${money.format(bucket.spent - bucket.limit)} over` : `${money.format(bucket.limit - bucket.spent)} left`}</span><label><span>Plan</span><input type="number" min="0" value={bucket.limit} onChange={(event) => updateBudget(bucket.id, event.target.value)} aria-label={`${bucket.name} budget limit`} /></label></div></article>;
                })}
              </div>
            </section>

            <section className="transaction-section"><div className="section-title"><div><h2>Review transactions</h2><p>Change a category and Clarity will use that choice next time.</p></div><span className="rule-count">{rules.length} learning {rules.length === 1 ? "rule" : "rules"}</span></div>
              <div className="transaction-table" role="table" aria-label="Imported statement transactions">
                <div className="table-row table-head" role="row"><span>Date</span><span>Merchant</span><span>Amount</span><span>Budget bucket</span><span>Source</span></div>
                {transactions.slice(0, 18).map((transaction) => {
                  const bucket = buckets.find((item) => item.id === transaction.bucketId);
                  return <div className="table-row" role="row" key={transaction.id}><span>{formattedDate(transaction.date)}</span><strong>{transaction.merchant}</strong><b className={transaction.amount < 0 ? "credit" : ""}>{preciseMoney.format(transaction.amount)}</b><label className="category-select"><span className="mini-dot" style={{ background: bucket?.color }} /><select value={transaction.bucketId} onChange={(event) => updateTransactionBucket(transaction.id, event.target.value)} aria-label={`Category for ${transaction.merchant}`}>{buckets.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><span className={transaction.learned ? "source-tag learned" : "source-tag"}>{transaction.adjusted ? "Learnt" : `${Math.round(transaction.confidence * 100)}%`}</span></div>;
                })}
              </div>
            </section>
          </> : <section className="empty-ledger"><div className="empty-illustration"><i /><i /><i /><span>⇩</span></div><div><p className="eyebrow">NO SPENDING DATA YET</p><h2>Make your first statement useful.</h2><p>Upload a PDF credit-card statement. Clarity reads the text on this device, sends it only to your local model, and gives you the final say on every category.</p><button className="secondary-button" onClick={() => inputRef.current?.click()}>Upload a statement <span>→</span></button></div><ul><li><span>1</span> Read PDF text in-browser</li><li><span>2</span> Sort with rules + local AI</li><li><span>3</span> Learn from your edits</li></ul></section>}
        </>}

        {activeTab === "Imports" && <section className="tab-panel"><div className="upload-panel"><span className="panel-symbol">⇩</span><p className="eyebrow">PDF STATEMENT INGESTION</p><h2>Drop in a monthly statement.</h2><p>Clarity extracts its text in this browser. It records transactions and import details locally, but never stores the original PDF.</p><button className="upload-button" onClick={() => inputRef.current?.click()}>Choose a PDF <span>→</span></button><small>Text-based credit-card statement PDFs work best.</small></div><div className="import-history"><div className="section-title"><div><h2>Import history</h2><p>Re-uploading a file refreshes that statement instead of duplicating it.</p></div></div>{imports.length ? imports.map((item) => <article className="import-row" key={item.id}><span className="file-mark">PDF</span><div><strong>{item.name}</strong><span>{item.pages} pages · {item.transactionCount} transactions · {new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" }).format(new Date(item.createdAt))}</span></div><span className={item.usedLocalModel ? "model-tag" : "model-tag muted"}>{item.usedLocalModel ? "Local AI" : "Rules"}</span></article>) : <div className="empty-history">Your processed statement history will appear here.</div>}</div></section>}

        {activeTab === "Learning" && <section className="tab-panel learning-panel"><div className="learning-intro"><span className="panel-symbol">✦</span><p className="eyebrow">CORRECTION MEMORY</p><h2>Your judgement is the training data.</h2><p>When you change a merchant’s bucket, Clarity saves a small matching rule in your local browser database. New imports check these rules before asking the model.</p></div><div className="rules-list"><div className="section-title"><div><h2>Saved rules</h2><p>Rules are stored on this device and can be removed at any time.</p></div><span className="rule-count">{rules.length} total</span></div>{rules.length ? rules.map((rule) => { const bucket = buckets.find((item) => item.id === rule.bucketId); return <article className="rule-row" key={rule.id}><span className="rule-spark">✦</span><div><strong>{rule.matcher}</strong><span>Matches future merchant descriptions containing this text</span></div><span className="rule-arrow">→</span><span className="bucket-badge" style={{ color: bucket?.color, backgroundColor: `${bucket?.color ?? "#8d8991"}18` }}>{bucket?.name ?? "Deleted bucket"}</span><button onClick={() => deleteRule(rule.id)} aria-label={`Remove rule for ${rule.matcher}`}>×</button></article>; }) : <div className="empty-history">Make a category change in the ledger and your first local rule will appear here.</div>}</div></section>}

        {activeTab === "Local AI" && <section className="tab-panel settings-panel"><div className="settings-hero"><span className="panel-symbol">◌</span><p className="eyebrow">LOCAL MODEL CONNECTION</p><h2>Keep intelligence on your machine.</h2><p>Clarity is configured for Ollama, but it never downloads or runs a model on its own. Choose a model you already have installed, then check the connection.</p></div><form className="settings-form" onSubmit={(event) => { event.preventDefault(); void saveSettings(); }}><label>Ollama endpoint<input value={settings.endpoint} onChange={(event) => setSettings((current) => ({ ...current, endpoint: event.target.value }))} /></label><label>Installed model<input value={settings.model} onChange={(event) => setSettings((current) => ({ ...current, model: event.target.value }))} /></label><div className="engine-status"><span className={modelStatus === "ready" ? "status-dot online" : "status-dot"} /><div><strong>{modelStatus === "ready" ? "Local model is available" : modelStatus === "checking" ? "Checking your local endpoint…" : "No local model found"}</strong><span>{modelStatus === "ready" ? "PDF rows will be categorized by your local model." : "You can still import statements with saved rules and offline matching."}</span></div></div><div className="form-actions"><button className="secondary-button" type="button" onClick={() => void checkModel()}>Check connection</button><button className="upload-button" type="submit">Save local settings</button></div></form><div className="privacy-notes"><article><span>⌂</span><div><strong>Statement privacy</strong><p>PDF bytes are read in this browser and are not uploaded or retained by Clarity.</p></div></article><article><span>◌</span><div><strong>Classification privacy</strong><p>When available, transaction text is sent directly to your configured local model endpoint.</p></div></article><article><span>✦</span><div><strong>Learning privacy</strong><p>Your bucket rules and ledger are persisted in your browser’s IndexedDB storage.</p></div></article></div></section>}
      </section>

      <footer className="mobile-tabs" aria-label="Mobile navigation">{[["Dashboard", "⌁"], ["Imports", "⇩"], ["Learning", "✦"], ["Local AI", "◌"]].map(([label, glyph]) => <button key={label} className={activeTab === label ? "selected" : ""} onClick={() => setActiveTab(label)}><span>{glyph}</span>{label}</button>)}</footer>
      {notice && <div className="toast" role="status">{notice}</div>}
    </main>
  );
}
